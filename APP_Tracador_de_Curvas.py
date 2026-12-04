# Importações de bibliotecas necessárias
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
import time
import json
import os
import math
from threading import Thread, Event

try:
    import serial
    import serial.tools.list_ports
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False


class IVCurveApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Curva I-V e P-V - Serial ou Manual - Eixos Duplos")

        # Variáveis de controle (modo serial)
        self.porta = None
        self.baud_rate = 9600
        self.running = Event()
        self.arduino = None
        self.connected = False
        self.waiting_for_start = False

        # Variáveis de controle (modo manual)
        self.collecting = False

        # Listas para armazenar os dados (comuns a ambos os modos)
        self.lista_tensao = []
        self.lista_corrente = []
        self.lista_potencia = []
        self.timestamps = []

        # Configuração da interface
        self.setup_ui()

        # Carregar configurações salvas
        self.load_settings()

        # Aplica o modo inicial selecionado
        self.on_mode_change()

    def setup_ui(self):
        # Frame de seleção de modo de aquisição
        mode_frame = ttk.Frame(self.root, padding="10")
        mode_frame.pack(fill=tk.X)

        ttk.Label(mode_frame, text="Modo de Aquisição:").pack(side=tk.LEFT, padx=5)
        self.mode_var = tk.StringVar(value='serial' if SERIAL_AVAILABLE else 'manual')

        self.mode_serial_rb = ttk.Radiobutton(
            mode_frame, text="Conexão Serial (Arduino)", value='serial',
            variable=self.mode_var, command=self.on_mode_change)
        self.mode_serial_rb.pack(side=tk.LEFT, padx=5)
        if not SERIAL_AVAILABLE:
            self.mode_serial_rb.config(state=tk.DISABLED)

        self.mode_manual_rb = ttk.Radiobutton(
            mode_frame, text="Inserção Manual de Pontos", value='manual',
            variable=self.mode_var, command=self.on_mode_change)
        self.mode_manual_rb.pack(side=tk.LEFT, padx=5)

        self.mode_stc_rb = ttk.Radiobutton(
            mode_frame, text="Curva STC (Modelo de Diodo Único)", value='stc',
            variable=self.mode_var, command=self.on_mode_change)
        self.mode_stc_rb.pack(side=tk.LEFT, padx=5)

        self.mode_correcao_rb = ttk.Radiobutton(
            mode_frame, text="Correção G/T (a partir da STC)", value='correcao',
            variable=self.mode_var, command=self.on_mode_change)
        self.mode_correcao_rb.pack(side=tk.LEFT, padx=5)

        self.mode_inversa_rb = ttk.Radiobutton(
            mode_frame, text="Correção Medição → STC", value='inversa',
            variable=self.mode_var, command=self.on_mode_change)
        self.mode_inversa_rb.pack(side=tk.LEFT, padx=5)

        if not SERIAL_AVAILABLE:
            ttk.Label(mode_frame, text="(pyserial não instalado - modo serial indisponível)",
                      foreground="red").pack(side=tk.LEFT, padx=10)

        # Frame de controle da conexão serial
        self.serial_frame = ttk.Frame(self.root, padding="10")

        ttk.Label(self.serial_frame, text="Porta COM:").pack(side=tk.LEFT, padx=5)
        self.port_combobox = ttk.Combobox(self.serial_frame, width=10)
        self.port_combobox.pack(side=tk.LEFT, padx=5)

        ttk.Label(self.serial_frame, text="Baud Rate:").pack(side=tk.LEFT, padx=5)
        self.baud_combobox = ttk.Combobox(self.serial_frame, width=8,
                                           values=[9600, 19200, 38400, 57600, 115200])
        self.baud_combobox.set(self.baud_rate)
        self.baud_combobox.pack(side=tk.LEFT, padx=5)

        ttk.Button(self.serial_frame, text="Atualizar Portas",
                   command=self.refresh_ports).pack(side=tk.LEFT, padx=5)

        self.connect_btn = ttk.Button(self.serial_frame, text="🔌 Conectar",
                                       command=self.toggle_connection)
        self.connect_btn.pack(side=tk.LEFT, padx=5)

        if SERIAL_AVAILABLE:
            self.refresh_ports()

        # Frame de entrada manual de pontos
        self.manual_frame = ttk.Frame(self.root, padding="10")

        ttk.Label(self.manual_frame, text="Tensão (V):").pack(side=tk.LEFT, padx=5)
        self.tensao_var = tk.StringVar()
        self.tensao_entry = ttk.Entry(self.manual_frame, width=10, textvariable=self.tensao_var)
        self.tensao_entry.pack(side=tk.LEFT, padx=5)

        ttk.Label(self.manual_frame, text="Corrente (A):").pack(side=tk.LEFT, padx=5)
        self.corrente_var = tk.StringVar()
        self.corrente_entry = ttk.Entry(self.manual_frame, width=10, textvariable=self.corrente_var)
        self.corrente_entry.pack(side=tk.LEFT, padx=5)

        self.corrente_entry.bind('<Return>', lambda e: self.add_point())
        self.tensao_entry.bind('<Return>', lambda e: self.corrente_entry.focus())

        self.add_point_btn = ttk.Button(self.manual_frame, text="➕ Adicionar Ponto",
                                         command=self.add_point, state=tk.DISABLED)
        self.add_point_btn.pack(side=tk.LEFT, padx=5)

        self.remove_last_btn = ttk.Button(self.manual_frame, text="↩ Remover Último",
                                           command=self.remove_last_point, state=tk.DISABLED)
        self.remove_last_btn.pack(side=tk.LEFT, padx=5)

        # Frame do modelo de diodo único (curva STC teórica)
        self.stc_frame = ttk.Frame(self.root, padding="10")

        stc_defaults = [
            ("I_L (A):", 'stc_il_var', "3.2"),
            ("I_0 (A):", 'stc_i0_var', "2.91e-5"),
            ("n:", 'stc_n_var', "2.0"),
            ("T (K):", 'stc_t_var', "300.0"),
            ("Ns:", 'stc_ns_var', "36"),
            ("Pontos:", 'stc_pontos_var', "500"),
        ]
        for label, attr_name, default in stc_defaults:
            ttk.Label(self.stc_frame, text=label).pack(side=tk.LEFT, padx=(5, 0))
            var = tk.StringVar(value=default)
            setattr(self, attr_name, var)
            ttk.Entry(self.stc_frame, width=8, textvariable=var).pack(side=tk.LEFT, padx=5)

        self.generate_stc_btn = ttk.Button(self.stc_frame, text="▶ Gerar Curva STC",
                                            command=self.generate_stc_curve)
        self.generate_stc_btn.pack(side=tk.LEFT, padx=5)

        # Frame de correção da curva STC para irradiância (G) e temperatura (T) arbitrárias
        self.correction_frame = ttk.Frame(self.root, padding="10")

        corr_row1 = ttk.Frame(self.correction_frame)
        corr_row1.pack(fill=tk.X)
        ttk.Label(corr_row1, text="Parâmetros do modelo em STC:").pack(side=tk.LEFT, padx=(5, 10))

        corr_base_defaults = [
            ("I_L (A):", 'corr_il_var', "3.2"),
            ("I_0 (A):", 'corr_i0_var', "2.91e-5"),
            ("n:", 'corr_n_var', "2.0"),
            ("T_stc (K):", 'corr_tstc_var', "300.0"),
            ("Ns:", 'corr_ns_var', "36"),
            ("Pontos:", 'corr_pontos_var', "500"),
        ]
        for label, attr_name, default in corr_base_defaults:
            ttk.Label(corr_row1, text=label).pack(side=tk.LEFT, padx=(5, 0))
            var = tk.StringVar(value=default)
            setattr(self, attr_name, var)
            ttk.Entry(corr_row1, width=8, textvariable=var).pack(side=tk.LEFT, padx=5)

        corr_row2 = ttk.Frame(self.correction_frame)
        corr_row2.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(corr_row2, text="Condições de operação:      ").pack(side=tk.LEFT, padx=(5, 10))

        corr_operating_defaults = [
            ("G (W/m²):", 'corr_g_var', "1000"),
            ("G_stc (W/m²):", 'corr_gstc_var', "1000"),
            ("T (K):", 'corr_top_var', "298.0"),
            ("Kv (V/°C):", 'corr_kv_var', "-0.079"),
        ]
        for label, attr_name, default in corr_operating_defaults:
            ttk.Label(corr_row2, text=label).pack(side=tk.LEFT, padx=(5, 0))
            var = tk.StringVar(value=default)
            setattr(self, attr_name, var)
            ttk.Entry(corr_row2, width=8, textvariable=var).pack(side=tk.LEFT, padx=5)

        self.generate_correction_btn = ttk.Button(corr_row2, text="▶ Gerar Curva Corrigida",
                                                    command=self.generate_corrected_curve)
        self.generate_correction_btn.pack(side=tk.LEFT, padx=5)

        # Frame de correção inversa: leva uma curva MEDIDA (já traçada) de volta para STC
        self.inversa_frame = ttk.Frame(self.root, padding="10")

        inv_row0 = ttk.Frame(self.inversa_frame)
        inv_row0.pack(fill=tk.X)
        ttk.Label(inv_row0,
                  text="Use 'Carregar Dados' ou o modo Manual para inserir a curva medida. Depois informe as condições da medição:"
                  ).pack(side=tk.LEFT, padx=5)

        inv_row = ttk.Frame(self.inversa_frame)
        inv_row.pack(fill=tk.X, pady=(5, 0))

        inversa_defaults = [
            ("G medição (W/m²):", 'inv_gmed_var', "1000"),
            ("T medição (K):", 'inv_tmed_var', "298.0"),
            ("G_stc (W/m²):", 'inv_gstc_var', "1000"),
            ("T_stc (K):", 'inv_tstc_var', "300.0"),
            ("Kv (V/°C):", 'inv_kv_var', "-0.079"),
        ]
        for label, attr_name, default in inversa_defaults:
            ttk.Label(inv_row, text=label).pack(side=tk.LEFT, padx=(5, 0))
            var = tk.StringVar(value=default)
            setattr(self, attr_name, var)
            ttk.Entry(inv_row, width=8, textvariable=var).pack(side=tk.LEFT, padx=5)

        self.correct_to_stc_btn = ttk.Button(inv_row, text="◀ Corrigir para STC",
                                              command=self.correct_to_stc)
        self.correct_to_stc_btn.pack(side=tk.LEFT, padx=5)

        # Frame de botões (comuns aos cinco modos)
        btn_frame = ttk.Frame(self.root, padding="10")
        btn_frame.pack(fill=tk.X)

        self.start_btn = ttk.Button(btn_frame, text="▶ Iniciar Coleta",
                                     command=self.start_collection, state=tk.DISABLED)
        self.start_btn.pack(side=tk.LEFT, padx=5)

        self.stop_btn = ttk.Button(btn_frame, text="⏹ Parar Coleta",
                                    command=self.stop_collection, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=5)

        self.new_measure_btn = ttk.Button(btn_frame, text="🔄 Nova Medição",
                                           command=self.new_measurement, state=tk.DISABLED)
        self.new_measure_btn.pack(side=tk.LEFT, padx=5)

        self.save_btn = ttk.Button(btn_frame, text="💾 Salvar Dados",
                                    command=self.save_data, state=tk.DISABLED)
        self.save_btn.pack(side=tk.LEFT, padx=5)

        self.load_btn = ttk.Button(btn_frame, text="📂 Carregar Dados",
                                    command=self.load_data)
        self.load_btn.pack(side=tk.LEFT, padx=5)

        self.export_btn = ttk.Button(btn_frame, text="📊 Exportar Gráfico",
                                      command=self.export_plot, state=tk.DISABLED)
        self.export_btn.pack(side=tk.LEFT, padx=5)

        self.compare_btn = ttk.Button(btn_frame, text="🔍 Comparar Curvas",
                                       command=self.compare_curves)
        self.compare_btn.pack(side=tk.LEFT, padx=5)

        self.clear_btn = ttk.Button(btn_frame, text="🗑 Limpar",
                                     command=self.clear_data, state=tk.DISABLED)
        self.clear_btn.pack(side=tk.LEFT, padx=5)

        # Área de status
        self.status_var = tk.StringVar(value="Selecione o modo de aquisição")
        status_bar = ttk.Frame(self.root)
        status_bar.pack(fill=tk.X, padx=10, pady=5)
        ttk.Label(status_bar, textvariable=self.status_var).pack(side=tk.LEFT)

        self.point_count_var = tk.StringVar(value="Pontos: 0")
        ttk.Label(status_bar, textvariable=self.point_count_var).pack(side=tk.RIGHT)

        # Configuração do gráfico
        self.setup_plot()

    def setup_plot(self):
        # Criar figura do matplotlib com eixos duplos
        self.fig = Figure(figsize=(12, 6), dpi=100)
        self.ax_iv = self.fig.add_subplot(111)

        self.ax_iv.set_xlabel('Tensão (V)')
        self.ax_iv.set_ylabel('Corrente (A)', color='blue')
        self.ax_iv.tick_params(axis='y', labelcolor='blue')
        self.ax_iv.grid(True, linestyle='--', alpha=0.6)
        self.ax_iv.set_title('CURVA I-V e P-V (Eixos Duplos)')

        self.line_iv, = self.ax_iv.plot([], [], 'bo-', markersize=5, label='Curva I-V')

        self.ax_pv = self.ax_iv.twinx()
        self.ax_pv.set_ylabel('Potência (W)', color='red')
        self.ax_pv.tick_params(axis='y', labelcolor='red')

        self.line_pv, = self.ax_pv.plot([], [], 'rs-', markersize=5, label='Curva P-V')

        self.mpp_marker_iv, = self.ax_iv.plot([], [], marker='o', color='black',
                                               markersize=12, linestyle='None', label='MPP')
        self.mpp_marker_pv, = self.ax_pv.plot([], [], marker='o', color='black',
                                               markersize=12, linestyle='None')
        # Criada uma única vez e apenas atualizada depois (ver update_plot) para que a
        # posição escolhida pelo usuário ao arrastá-la seja preservada entre atualizações
        self.mpp_annotation = self.ax_pv.annotate(
            '', xy=(0, 0), xycoords='data', xytext=(1.05, 0.5), textcoords='axes fraction',
            fontsize=9, fontweight='bold', color='black', ha='left', va='center',
            annotation_clip=False,
            bbox=dict(boxstyle='round,pad=0.4', facecolor='lightyellow',
                      edgecolor='black', alpha=0.95),
            arrowprops=dict(arrowstyle='->', color='black', lw=1.1, shrinkA=0, shrinkB=8))
        self.mpp_annotation.draggable(True)

        lines = [self.line_iv, self.line_pv, self.mpp_marker_iv]
        labels = [line.get_label() for line in lines]
        self.ax_iv.legend(lines, labels, loc='upper right')

        # Reserva uma margem à direita, fora da área de plotagem, para a caixa de MPP
        self.fig.subplots_adjust(left=0.08, right=0.75, top=0.92, bottom=0.1)

        self.canvas = FigureCanvasTkAgg(self.fig, master=self.root)
        self.canvas.draw()

        toolbar = NavigationToolbar2Tk(self.canvas, self.root, pack_toolbar=False)
        toolbar.update()
        toolbar.pack(fill=tk.X)

        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    # ------------------------------------------------------------------
    # Alternância de modo
    # ------------------------------------------------------------------
    def on_mode_change(self):
        mode = self.mode_var.get()

        self.serial_frame.pack_forget()
        self.manual_frame.pack_forget()
        self.stc_frame.pack_forget()
        self.correction_frame.pack_forget()
        self.inversa_frame.pack_forget()

        if mode == 'serial':
            self.serial_frame.pack(fill=tk.X, before=self._btn_frame_ref())
        elif mode == 'manual':
            self.manual_frame.pack(fill=tk.X, before=self._btn_frame_ref())
        elif mode == 'stc':
            self.stc_frame.pack(fill=tk.X, before=self._btn_frame_ref())
        elif mode == 'correcao':
            self.correction_frame.pack(fill=tk.X, before=self._btn_frame_ref())
        else:
            self.inversa_frame.pack(fill=tk.X, before=self._btn_frame_ref())

        self.refresh_start_button_availability()

    def _btn_frame_ref(self):
        # Os frames de modo devem ficar sempre acima do frame de botões
        return self.start_btn.master

    def refresh_start_button_availability(self):
        """Habilita/desabilita o botão Iniciar Coleta conforme o modo e estado atual"""
        if self.running.is_set() or self.collecting:
            return  # coleta em andamento, não mexe

        mode = self.mode_var.get()
        if mode == 'serial':
            self.start_btn.config(state=tk.NORMAL if self.connected else tk.DISABLED)
        elif mode == 'manual':
            self.start_btn.config(state=tk.NORMAL)
        else:
            # Modos STC, Correção G/T e Correção Medição→STC: geração feita pelo botão próprio de cada aba
            self.start_btn.config(state=tk.DISABLED)

    def set_mode_controls_enabled(self, enabled):
        """Bloqueia a troca de modo enquanto uma coleta estiver ativa"""
        state = tk.NORMAL if enabled else tk.DISABLED
        if SERIAL_AVAILABLE:
            self.mode_serial_rb.config(state=state)
        self.mode_manual_rb.config(state=state)
        self.mode_stc_rb.config(state=state)
        self.mode_correcao_rb.config(state=state)
        self.mode_inversa_rb.config(state=state)

    # ------------------------------------------------------------------
    # Modo serial (Arduino)
    # ------------------------------------------------------------------
    def toggle_connection(self):
        if not self.connected:
            self.connect_arduino()
        else:
            self.disconnect_arduino()

    def connect_arduino(self):
        self.porta = self.port_combobox.get()
        try:
            self.baud_rate = int(self.baud_combobox.get())
        except ValueError:
            messagebox.showerror("Erro", "Baud rate inválido!")
            return

        if not self.porta:
            messagebox.showerror("Erro", "Selecione uma porta COM válida!")
            return

        try:
            self.arduino = serial.Serial(self.porta, self.baud_rate, timeout=1)
            time.sleep(2)  # Aguarda inicialização do Arduino
            self.connected = True
            self.connect_btn.config(text="🔌 Desconectar")
            self.status_var.set("Conectado - Pronto para coletar dados")
            self.clear_btn.config(state=tk.NORMAL)
            self.refresh_start_button_availability()
            self.save_settings()
        except serial.SerialException as e:
            messagebox.showerror("Erro", f"Falha ao conectar:\n{str(e)}")
            self.status_var.set("Falha na conexão")

    def disconnect_arduino(self):
        if self.running.is_set():
            self.stop_collection()

        if self.arduino and self.arduino.is_open:
            self.arduino.close()

        self.connected = False
        self.connect_btn.config(text="🔌 Conectar")
        self.status_var.set("Desconectado")
        self.refresh_start_button_availability()

    def refresh_ports(self):
        ports = [port.device for port in serial.tools.list_ports.comports()]
        self.port_combobox['values'] = ports
        if ports:
            self.port_combobox.set(ports[0])

    def collect_data(self):
        try:
            while self.running.is_set():
                if self.arduino.in_waiting > 0:
                    linha = self.arduino.readline().decode('utf-8').rstrip()

                    if self.waiting_for_start and linha == 'I':
                        self.lista_tensao = []
                        self.lista_corrente = []
                        self.lista_potencia = []
                        self.timestamps = []
                        self.waiting_for_start = False
                        self.status_var.set("Coletando dados...")
                        self.root.event_generate('<<DataCleared>>')
                        continue

                    if not self.waiting_for_start and linha.startswith("V=") and ',' in linha:
                        try:
                            partes = linha.split(',')
                            tensao = float(partes[0].split('=')[1])
                            corrente = float(partes[1].split('=')[1])
                            potencia = tensao * corrente

                            self.lista_tensao.append(tensao)
                            self.lista_corrente.append(corrente)
                            self.lista_potencia.append(potencia)
                            self.timestamps.append(time.time())

                            self.root.event_generate('<<DataPoint>>')

                        except (IndexError, ValueError) as erro:
                            print(f"Dado inválido: {linha} | Erro: {erro}")

                    if not self.waiting_for_start and linha.startswith("T"):
                        self.status_var.set("Coleta finalizada pelo Arduino")
                        self.running.clear()

        except serial.SerialException as e:
            self.status_var.set(f"Erro de comunicação: {e}")
            messagebox.showerror("Erro", f"Falha na comunicação serial:\n{str(e)}")
            self.disconnect_arduino()
            self.running.clear()

        finally:
            self.root.event_generate('<<CollectionStopped>>')

    def update_interface(self):
        if self.running.is_set():
            self.point_count_var.set(f"Pontos: {len(self.lista_tensao)}")
            self.root.after(500, self.update_interface)
        else:
            self.point_count_var.set(f"Pontos: {len(self.lista_tensao)} (Finalizado)")

    # ------------------------------------------------------------------
    # Modo manual
    # ------------------------------------------------------------------
    def add_point(self):
        if not self.collecting:
            messagebox.showwarning("Aviso", "Clique em 'Iniciar Coleta' antes de adicionar pontos!")
            return

        try:
            tensao = float(self.tensao_var.get().replace(',', '.'))
            corrente = float(self.corrente_var.get().replace(',', '.'))
        except ValueError:
            messagebox.showerror("Erro", "Informe valores numéricos válidos para Tensão e Corrente!")
            return

        potencia = tensao * corrente

        self.lista_tensao.append(tensao)
        self.lista_corrente.append(corrente)
        self.lista_potencia.append(potencia)
        self.timestamps.append(time.time())

        self.tensao_var.set("")
        self.corrente_var.set("")
        self.tensao_entry.focus()

        self.point_count_var.set(f"Pontos: {len(self.lista_tensao)}")
        self.update_button_states_common()
        self.update_plot()

    def remove_last_point(self):
        if not self.lista_tensao:
            return
        self.lista_tensao.pop()
        self.lista_corrente.pop()
        self.lista_potencia.pop()
        self.timestamps.pop()
        self.point_count_var.set(f"Pontos: {len(self.lista_tensao)}")
        self.update_button_states_common()
        self.update_plot()

    # ------------------------------------------------------------------
    # Modo STC (modelo de diodo único)
    # ------------------------------------------------------------------
    @staticmethod
    def _compute_diode_curve(I_L, I_0, n, T, Ns, pontos):
        """Calcula a curva I-V do modelo de diodo único a uma dada temperatura T (K)

        I = I_L - I_0 * [ exp( q*V / (n*Ns*k*T) ) - 1 ]
        """
        q = 1.602176634e-19   # carga elementar (C)
        k = 1.380649e-23      # constante de Boltzmann (J/K)

        VT_mod = n * Ns * k * T / q               # tensão térmica do módulo
        V_oc = VT_mod * math.log(I_L / I_0 + 1.0)  # tensão de circuito aberto

        tensao = [V_oc * i / (pontos - 1) for i in range(pontos)]
        corrente = [I_L - I_0 * (math.exp(v / VT_mod) - 1.0) for v in tensao]
        return tensao, corrente

    def generate_stc_curve(self):
        """Gera a curva I-V/P-V teórica em STC a partir do modelo de diodo único"""
        try:
            I_L = float(self.stc_il_var.get().replace(',', '.'))
            I_0 = float(self.stc_i0_var.get().replace(',', '.'))
            n = float(self.stc_n_var.get().replace(',', '.'))
            T = float(self.stc_t_var.get().replace(',', '.'))
            Ns = int(float(self.stc_ns_var.get().replace(',', '.')))
            pontos = int(float(self.stc_pontos_var.get().replace(',', '.')))
        except ValueError:
            messagebox.showerror("Erro", "Informe valores numéricos válidos para os parâmetros do modelo!")
            return

        if I_L <= 0 or I_0 <= 0 or n <= 0 or T <= 0 or Ns <= 0 or pontos < 2:
            messagebox.showerror("Erro", "Os parâmetros devem ser positivos (e o nº de pontos >= 2)!")
            return

        tensao, corrente = self._compute_diode_curve(I_L, I_0, n, T, Ns, pontos)
        potencia = [v * i for v, i in zip(tensao, corrente)]

        self.lista_tensao = tensao
        self.lista_corrente = corrente
        self.lista_potencia = potencia
        self.timestamps = []

        self._last_stc_params = {
            "I_L": I_L, "I_0": I_0, "n": n, "T": T, "Ns": Ns, "pontos": pontos
        }

        i_sc = corrente[0]
        v_mpp, i_mpp, p_mpp = self._find_mpp(tensao, corrente, potencia)

        self.point_count_var.set(f"Pontos: {len(tensao)}")
        self.status_var.set(
            f"Curva STC gerada — I_sc={i_sc:.3f}A  V_oc={tensao[-1]:.2f}V  "
            f"MPP: V={v_mpp:.2f}V I={i_mpp:.2f}A P={p_mpp:.2f}W"
        )
        self.update_button_states_common()
        self.update_plot()

    def generate_corrected_curve(self):
        """Corrige a curva teórica STC para irradiância (G) e temperatura (T) de operação

        Tensão:   V(G,T) = V_stc + Kv * (T - T_stc)      (deslocamento pelo coeficiente de tensão)
        Corrente: I(G,T) = I_stc * (G / G_stc)           (proporcional à irradiância)
        """
        try:
            I_L = float(self.corr_il_var.get().replace(',', '.'))
            I_0 = float(self.corr_i0_var.get().replace(',', '.'))
            n = float(self.corr_n_var.get().replace(',', '.'))
            T_stc = float(self.corr_tstc_var.get().replace(',', '.'))
            Ns = int(float(self.corr_ns_var.get().replace(',', '.')))
            pontos = int(float(self.corr_pontos_var.get().replace(',', '.')))
            G = float(self.corr_g_var.get().replace(',', '.'))
            G_stc = float(self.corr_gstc_var.get().replace(',', '.'))
            T_op = float(self.corr_top_var.get().replace(',', '.'))
            Kv = float(self.corr_kv_var.get().replace(',', '.'))
        except ValueError:
            messagebox.showerror("Erro", "Informe valores numéricos válidos para os parâmetros!")
            return

        if I_L <= 0 or I_0 <= 0 or n <= 0 or T_stc <= 0 or Ns <= 0 or pontos < 2 or G <= 0 or G_stc <= 0 or T_op <= 0:
            messagebox.showerror("Erro", "Os parâmetros devem ser positivos (e o nº de pontos >= 2)!")
            return

        tensao_stc, corrente_stc = self._compute_diode_curve(I_L, I_0, n, T_stc, Ns, pontos)

        delta_T = T_op - T_stc
        tensao = [v + Kv * delta_T for v in tensao_stc]
        corrente = [i * (G / G_stc) for i in corrente_stc]

        pontos_validos = [(v, i) for v, i in zip(tensao, corrente) if v >= 0]
        if not pontos_validos:
            messagebox.showwarning("Aviso", "A correção resultou em uma curva inválida (tensão negativa em todos os pontos). Verifique os parâmetros.")
            return
        tensao, corrente = (list(vals) for vals in zip(*pontos_validos))
        potencia = [v * i for v, i in zip(tensao, corrente)]

        self.lista_tensao = tensao
        self.lista_corrente = corrente
        self.lista_potencia = potencia
        self.timestamps = []

        self._last_correction_params = {
            "I_L_stc": I_L, "I_0_stc": I_0, "n": n, "T_stc": T_stc, "Ns": Ns, "pontos": pontos,
            "G": G, "G_stc": G_stc, "T": T_op, "Kv": Kv
        }

        i_sc = corrente[0]
        v_mpp, i_mpp, p_mpp = self._find_mpp(tensao, corrente, potencia)

        self.point_count_var.set(f"Pontos: {len(tensao)}")
        self.status_var.set(
            f"Curva corrigida (G={G:.0f} W/m², T={T_op:.1f} K) — I_sc={i_sc:.3f}A  V_oc={tensao[-1]:.2f}V  "
            f"MPP: V={v_mpp:.2f}V I={i_mpp:.2f}A P={p_mpp:.2f}W"
        )
        self.update_button_states_common()
        self.update_plot()

    def correct_to_stc(self):
        """Corrige uma curva MEDIDA (já carregada/inserida) de volta para condições STC

        É o inverso de generate_corrected_curve:
        Tensão:   V_stc = V_medido - Kv * (T_medição - T_stc)
        Corrente: I_stc = I_medido * (G_stc / G_medição)
        """
        if not self.lista_tensao:
            messagebox.showwarning(
                "Aviso",
                "Nenhuma curva carregada! Use 'Carregar Dados' ou o modo Manual para "
                "inserir a curva medida antes de corrigir para STC."
            )
            return

        try:
            G_med = float(self.inv_gmed_var.get().replace(',', '.'))
            T_med = float(self.inv_tmed_var.get().replace(',', '.'))
            G_stc = float(self.inv_gstc_var.get().replace(',', '.'))
            T_stc = float(self.inv_tstc_var.get().replace(',', '.'))
            Kv = float(self.inv_kv_var.get().replace(',', '.'))
        except ValueError:
            messagebox.showerror("Erro", "Informe valores numéricos válidos para os parâmetros!")
            return

        if G_med <= 0 or T_med <= 0 or G_stc <= 0 or T_stc <= 0:
            messagebox.showerror("Erro", "G e T devem ser positivos!")
            return

        delta_T = T_med - T_stc
        ts_origem = self.timestamps if len(self.timestamps) == len(self.lista_tensao) \
            else [None] * len(self.lista_tensao)

        corrigidos = []
        for v_med, i_med, ts in zip(self.lista_tensao, self.lista_corrente, ts_origem):
            v_stc = v_med - Kv * delta_T
            i_stc = i_med * (G_stc / G_med)
            if v_stc >= 0:
                corrigidos.append((v_stc, i_stc, ts))

        if not corrigidos:
            messagebox.showwarning("Aviso", "A correção resultou em uma curva inválida (tensão negativa em todos os pontos). Verifique os parâmetros.")
            return

        tensao, corrente, timestamps = (list(vals) for vals in zip(*corrigidos))
        timestamps = [] if all(t is None for t in timestamps) else timestamps
        potencia = [v * i for v, i in zip(tensao, corrente)]

        self.lista_tensao = tensao
        self.lista_corrente = corrente
        self.lista_potencia = potencia
        self.timestamps = timestamps

        self._last_inverse_params = {
            "G_medicao": G_med, "T_medicao": T_med, "G_stc": G_stc, "T_stc": T_stc, "Kv": Kv
        }

        i_sc = corrente[0]
        v_mpp, i_mpp, p_mpp = self._find_mpp(tensao, corrente, potencia)

        self.point_count_var.set(f"Pontos: {len(tensao)}")
        self.status_var.set(
            f"Curva corrigida para STC (a partir de G={G_med:.0f} W/m², T={T_med:.1f} K) — "
            f"I_sc={i_sc:.3f}A  V_oc={tensao[-1]:.2f}V  "
            f"MPP: V={v_mpp:.2f}V I={i_mpp:.2f}A P={p_mpp:.2f}W"
        )
        self.update_button_states_common()
        self.update_plot()

    # ------------------------------------------------------------------
    # Controle de coleta (comum aos cinco modos)
    # ------------------------------------------------------------------
    def start_collection(self):
        mode = self.mode_var.get()

        if mode == 'serial':
            if not self.connected or not self.arduino or not self.arduino.is_open:
                messagebox.showerror("Erro", "Não há conexão com o Arduino!")
                return

            self.status_var.set("Aguardando comando 'I' do Arduino...")
            self.waiting_for_start = True
            self.running.set()
            self.collect_thread = Thread(target=self.collect_data, daemon=True)
            self.collect_thread.start()
            self.update_interface()
        elif mode == 'manual':
            self.collecting = True
            self.status_var.set("Coletando dados - insira Tensão e Corrente e clique em 'Adicionar Ponto'")
            self.tensao_entry.focus()
        elif mode == 'stc':
            # Modo STC: não há coleta contínua, apenas gera a curva teórica
            self.generate_stc_curve()
            return
        elif mode == 'correcao':
            # Modo Correção G/T: não há coleta contínua, apenas gera a curva corrigida
            self.generate_corrected_curve()
            return
        else:
            # Modo Correção Medição→STC: não há coleta contínua, apenas corrige a curva medida
            self.correct_to_stc()
            return

        self.set_mode_controls_enabled(False)
        self.update_button_states(started=True)

    def stop_collection(self):
        mode = self.mode_var.get()

        if mode == 'serial':
            self.running.clear()
            self.waiting_for_start = False
        else:
            self.collecting = False

        self.status_var.set("Coleta finalizada")
        self.set_mode_controls_enabled(True)
        self.update_button_states(started=False)

    def new_measurement(self):
        if self.running.is_set() or self.collecting:
            messagebox.showwarning("Aviso", "Pare a medição atual primeiro!")
            return

        if messagebox.askyesno("Nova Medição", "Deseja iniciar uma nova medição?\nOs dados atuais serão limpos."):
            self.clear_data(confirm=False)
            self.start_collection()

    def update_button_states(self, started=False):
        """Atualiza os estados dos botões conforme o estado da coleta"""
        mode = self.mode_var.get()

        self.start_btn.config(state=tk.DISABLED if started else tk.NORMAL)
        if not started:
            self.refresh_start_button_availability()

        self.stop_btn.config(state=tk.NORMAL if started else tk.DISABLED)
        self.add_point_btn.config(state=tk.NORMAL if (started and mode == 'manual') else tk.DISABLED)
        self.new_measure_btn.config(state=tk.DISABLED if started else tk.NORMAL)
        self.save_btn.config(state=tk.DISABLED if started else (tk.NORMAL if self.lista_tensao else tk.DISABLED))
        self.export_btn.config(state=tk.DISABLED if started else (tk.NORMAL if self.lista_tensao else tk.DISABLED))
        self.remove_last_btn.config(state=tk.DISABLED if started else (tk.NORMAL if self.lista_tensao else tk.DISABLED))
        self.clear_btn.config(state=tk.DISABLED if started else tk.NORMAL)

    def update_button_states_common(self):
        """Atualiza estados de botões sensíveis à lista de dados sem alterar o estado de 'started'"""
        started = self.running.is_set() or self.collecting
        self.update_button_states(started=started)

    # ------------------------------------------------------------------
    # Dados / arquivo
    # ------------------------------------------------------------------
    def save_data(self):
        if not self.lista_tensao:
            messagebox.showwarning("Aviso", "Nenhum dado para salvar!")
            return

        default_filename = time.strftime("dados_%Y%m%d_%H%M%S.json")
        file_path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            initialfile=default_filename
        )

        if file_path:
            data = {
                "tensao": self.lista_tensao,
                "corrente": self.lista_corrente,
                "potencia": self.lista_potencia,
                "timestamps": self.timestamps,
                "metadata": {
                    "origem": self.mode_var.get(),
                    "baud_rate": self.baud_rate if self.mode_var.get() == 'serial' else None,
                    "porta": self.porta if self.mode_var.get() == 'serial' else None,
                    "parametros_diodo_unico": getattr(self, '_last_stc_params', None) if self.mode_var.get() == 'stc' else None,
                    "parametros_correcao_g_t": getattr(self, '_last_correction_params', None) if self.mode_var.get() == 'correcao' else None,
                    "parametros_correcao_inversa": getattr(self, '_last_inverse_params', None) if self.mode_var.get() == 'inversa' else None,
                    "data_coleta": time.strftime("%Y-%m-%d %H:%M:%S")
                }
            }

            try:
                with open(file_path, 'w') as f:
                    json.dump(data, f, indent=4)
                self.status_var.set(f"Dados salvos em {os.path.basename(file_path)}")
            except Exception as e:
                messagebox.showerror("Erro", f"Falha ao salvar dados:\n{str(e)}")

    def load_data(self):
        """Carrega pontos previamente salvos em um arquivo JSON"""
        if self.running.is_set() or self.collecting:
            messagebox.showwarning("Aviso", "Pare a coleta antes de carregar dados!")
            return

        file_path = filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not file_path:
            return

        try:
            tensao, corrente, potencia, timestamps = self._load_iv_json(file_path)
            self.lista_tensao = tensao
            self.lista_corrente = corrente
            self.lista_potencia = potencia
            self.timestamps = timestamps

            self.point_count_var.set(f"Pontos: {len(self.lista_tensao)}")
            self.status_var.set(f"Dados carregados de {os.path.basename(file_path)}")
            self.update_button_states_common()
            self.update_plot()
        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao carregar dados:\n{str(e)}")

    @staticmethod
    def _load_iv_json(file_path):
        """Lê um arquivo JSON de curva I-V e retorna (tensao, corrente, potencia, timestamps)"""
        with open(file_path, 'r') as f:
            data = json.load(f)

        tensao = list(data.get("tensao", []))
        corrente = list(data.get("corrente", []))
        potencia = list(data.get("potencia", []))
        timestamps = list(data.get("timestamps", []))

        if not potencia and tensao and corrente:
            potencia = [v * i for v, i in zip(tensao, corrente)]

        return tensao, corrente, potencia, timestamps

    @staticmethod
    def _find_mpp(tensao, corrente, potencia):
        """Retorna (tensao, corrente, potencia) no ponto de máxima potência medido"""
        idx_mpp = max(range(len(potencia)), key=lambda i: potencia[i])
        return tensao[idx_mpp], corrente[idx_mpp], potencia[idx_mpp]

    def compare_curves(self):
        """Carrega duas curvas de arquivos JSON e as plota juntas, em uma janela separada, para comparação"""
        file1 = filedialog.askopenfilename(
            title="Selecione o arquivo da Curva 1",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not file1:
            return

        file2 = filedialog.askopenfilename(
            title="Selecione o arquivo da Curva 2",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not file2:
            return

        try:
            tensao1, corrente1, potencia1, _ = self._load_iv_json(file1)
            tensao2, corrente2, potencia2, _ = self._load_iv_json(file2)
        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao carregar arquivos:\n{str(e)}")
            return

        if not tensao1 or not tensao2:
            messagebox.showwarning("Aviso", "Um dos arquivos não contém dados válidos!")
            return

        nome1 = os.path.splitext(os.path.basename(file1))[0]
        nome2 = os.path.splitext(os.path.basename(file2))[0]

        janela = tk.Toplevel(self.root)
        janela.title(f"Comparação de Curvas: {nome1}  x  {nome2}")

        fig = Figure(figsize=(10, 6), dpi=100)
        ax_iv = fig.add_subplot(111)
        ax_iv.set_xlabel('Tensão (V)')
        ax_iv.set_ylabel('Corrente (A)')
        ax_iv.grid(True, linestyle='--', alpha=0.6)
        ax_iv.set_title('Comparação de Curvas I-V e P-V')

        ax_pv = ax_iv.twinx()
        ax_pv.set_ylabel('Potência (W)')

        line_iv1, = ax_iv.plot(tensao1, corrente1, 'bo-', markersize=5, label=f'I-V ({nome1})')
        line_iv2, = ax_iv.plot(tensao2, corrente2, 'go--', markersize=5, label=f'I-V ({nome2})')
        line_pv1, = ax_pv.plot(tensao1, potencia1, 'rs-', markersize=5, label=f'P-V ({nome1})')
        line_pv2, = ax_pv.plot(tensao2, potencia2, 'ms--', markersize=5, label=f'P-V ({nome2})')

        mpp1_iv, = ax_iv.plot([], [], marker='o', color='black', markersize=12,
                               linestyle='None', label=f'MPP ({nome1})')
        mpp2_iv, = ax_iv.plot([], [], marker='o', color='dimgray', markersize=12,
                               linestyle='None', label=f'MPP ({nome2})')

        offsets = [(15, 15), (15, -35)]
        for (tensao, corrente, potencia, mpp_marker_iv, cor_texto), offset in zip((
            (tensao1, corrente1, potencia1, mpp1_iv, 'black'),
            (tensao2, corrente2, potencia2, mpp2_iv, 'dimgray'),
        ), offsets):
            v_mpp, i_mpp, p_mpp = self._find_mpp(tensao, corrente, potencia)
            mpp_marker_iv.set_data([v_mpp], [i_mpp])
            ax_pv.plot([v_mpp], [p_mpp], marker='o', color=cor_texto, markersize=12, linestyle='None')
            mpp_annotation = ax_pv.annotate(
                f'MPP\nV={v_mpp:.3g}V  I={i_mpp:.3g}A\nP={p_mpp:.3g}W',
                xy=(v_mpp, p_mpp), xytext=offset, textcoords='offset points',
                fontsize=8, fontweight='bold', color=cor_texto, ha='left', va='bottom',
                annotation_clip=False,
                bbox=dict(boxstyle='round,pad=0.35', facecolor='white',
                          edgecolor=cor_texto, alpha=0.9),
                arrowprops=dict(arrowstyle='->', color=cor_texto, lw=1.0))
            # Permite ao usuário arrastar a caixa para o melhor lugar após o gráfico ser traçado
            mpp_annotation.draggable(True)

        lines = [line_iv1, line_iv2, line_pv1, line_pv2, mpp1_iv, mpp2_iv]
        labels = [line.get_label() for line in lines]
        ax_iv.legend(lines, labels, loc='best', fontsize=8)

        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=janela)
        canvas.draw()

        toolbar = NavigationToolbar2Tk(canvas, janela, pack_toolbar=False)
        toolbar.update()

        def exportar_comparacao():
            path = filedialog.asksaveasfilename(
                defaultextension=".png",
                filetypes=[("PNG files", "*.png"), ("PDF files", "*.pdf"), ("SVG files", "*.svg")],
                initialfile="comparacao_iv_pv.png",
                parent=janela
            )
            if path:
                try:
                    fig.savefig(path, dpi=300, bbox_inches='tight')
                except Exception as e:
                    messagebox.showerror("Erro", f"Falha ao exportar gráfico:\n{str(e)}", parent=janela)

        export_frame = ttk.Frame(janela, padding=5)
        ttk.Button(export_frame, text="📊 Exportar Comparação",
                   command=exportar_comparacao).pack(side=tk.LEFT, padx=5)

        toolbar.pack(fill=tk.X)
        export_frame.pack(fill=tk.X)
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        janela.geometry('950x680')

    def export_plot(self):
        if not self.lista_tensao:
            messagebox.showwarning("Aviso", "Nenhum dado para exportar!")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG files", "*.png"), ("PDF files", "*.pdf"), ("SVG files", "*.svg")],
            initialfile="curva_iv_pv.png"
        )

        if file_path:
            try:
                self.fig.savefig(file_path, dpi=300, bbox_inches='tight')
                self.status_var.set(f"Gráfico exportado como {os.path.basename(file_path)}")
            except Exception as e:
                messagebox.showerror("Erro", f"Falha ao exportar gráfico:\n{str(e)}")

    def clear_data(self, confirm=True):
        if self.running.is_set() or self.collecting:
            messagebox.showwarning("Aviso", "Pare a coleta antes de limpar os dados!")
            return

        if confirm and not messagebox.askyesno("Confirmar", "Deseja limpar todos os dados?"):
            return

        self.lista_tensao = []
        self.lista_corrente = []
        self.lista_potencia = []
        self.timestamps = []
        self.update_plot()
        self.point_count_var.set("Pontos: 0")
        self.status_var.set("Dados limpos")
        self.update_button_states(started=False)

    def update_plot(self):
        self.line_iv.set_data(self.lista_tensao, self.lista_corrente)
        self.line_pv.set_data(self.lista_tensao, self.lista_potencia)

        self.ax_iv.relim()
        self.ax_iv.autoscale_view()
        self.ax_pv.relim()
        self.ax_pv.autoscale_view()

        if self.lista_potencia:
            v_mpp, i_mpp, p_mpp = self._find_mpp(self.lista_tensao, self.lista_corrente, self.lista_potencia)

            self.mpp_marker_iv.set_data([v_mpp], [i_mpp])
            self.mpp_marker_pv.set_data([v_mpp], [p_mpp])
            self.mpp_annotation.xy = (v_mpp, p_mpp)
            self.mpp_annotation.set_text(f'MPP\nV={v_mpp:.3g}V  I={i_mpp:.3g}A\nP={p_mpp:.3g}W')
        else:
            self.mpp_marker_iv.set_data([], [])
            self.mpp_marker_pv.set_data([], [])
            self.mpp_annotation.set_text('')

        self.canvas.draw_idle()

    def load_settings(self):
        try:
            if os.path.exists('settings.json'):
                with open('settings.json', 'r') as f:
                    settings = json.load(f)
                    if SERIAL_AVAILABLE:
                        self.baud_combobox.set(settings.get('baud_rate', 9600))
                        if settings.get('last_port') in self.port_combobox['values']:
                            self.port_combobox.set(settings.get('last_port'))
                    saved_mode = settings.get('last_mode')
                    if saved_mode == 'serial' and not SERIAL_AVAILABLE:
                        saved_mode = 'manual'
                    if saved_mode:
                        self.mode_var.set(saved_mode)
        except Exception as e:
            print(f"Erro ao carregar configurações: {e}")

    def save_settings(self):
        settings = {
            'baud_rate': self.baud_combobox.get() if SERIAL_AVAILABLE else self.baud_rate,
            'last_port': self.port_combobox.get() if SERIAL_AVAILABLE else '',
            'last_mode': self.mode_var.get()
        }
        try:
            with open('settings.json', 'w') as f:
                json.dump(settings, f)
        except Exception as e:
            print(f"Erro ao salvar configurações: {e}")

    def on_closing(self):
        self.save_settings()
        if self.connected:
            self.disconnect_arduino()
        self.root.destroy()


def main():
    root = tk.Tk()
    app = IVCurveApp(root)

    root.bind('<<DataPoint>>', lambda e: app.update_plot())
    root.bind('<<DataCleared>>', lambda e: app.update_plot())
    root.bind('<<CollectionStopped>>', lambda e: app.stop_collection())
    root.protocol("WM_DELETE_WINDOW", app.on_closing)

    window_width = 1050
    window_height = 720
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    center_x = int(screen_width / 2 - window_width / 2)
    center_y = int(screen_height / 2 - window_height / 2)
    root.geometry(f'{window_width}x{window_height}+{center_x}+{center_y}')

    root.mainloop()


if __name__ == "__main__":
    main()
