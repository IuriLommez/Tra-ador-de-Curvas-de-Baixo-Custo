#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#define LFT 8 //botão de ir para a esquerda no menu
#define RGH 9 //botão de ir para a direita no menu
#define L_D 10 //botão de selecionar
#define back 11 //botão de voltar

/////////////////////////////////////////// definição de funções /////////////////////////////////////////////////
byte menu();
byte Mostrar_dados();
byte AlterarValor(int valor); // 1 - corrente e 2 - tensão
byte AlterarDelay();
void Tracar_curva();
void printLCD(float tensao, float corrente,int point, bool limpatela);
void printSerial(float tensao, float corrente);
void Chaveamento(int pin, int QualRele);
void config_delay(int nmr_config);
double lerCorrente();
double lerTensao();
bool confirmarSaida(int salvar); // 0 = Deseja Sair? // 1 = Deseja Salvar?
//////////////////////////////////////////////////////////////////////////////////////////////////////////////////

LiquidCrystal_I2C lcd(0x27,16,2);  // set the LCD address to 0x20 for a 16 chars and 2 line display
//pinos
int valor = 0;
int RL1 = 23;//3
int RL2 = 25;//4
int RL3 = 27;//5
int RL4 = 29;//6
int RL5 = 31;//8
int RL6 = 33;//9
int RL7 = 35;//24
int RL8 = 37;//25
int RL9 = 39;//26
int RL10 = 41;//27
int RL11 = 43;//28
int RL12 = 45;//n tinha
int RL13 = 47;
int RL_forca = 22;
int leitura_pin = 0;
float Voc = 0;
float Isc = 0;


//variáveis para pontos da curva
double Vcc1 = 0;//tensão ponto 1
double Vcc2 = 0;//tensão ponto 2
double Vcc3 = 0;//tensão ponto 3
double Vcc4 = 0;//tensão ponto 4
double Vcc5 = 0;//tensão ponto 5
double Vcc6 = 0;//tensão ponto 6
double Vcc7 = 0;//tensão ponto 7
double Vcc8 = 0;//tensão ponto 8
double Vcc9 = 0;//tensão ponto 9
double Vcc10 = 0;//tensão ponto 10
double Vcc11 = 0;//tensão ponto 11
double Vcc12 = 0;//tensão ponto 12
double Vcc13 = 0;//tensão ponto 13

double Acc1 = 0;//corrente ponto 1
double Acc2 = 0;//corrente ponto 2
double Acc3 = 0;//corrente ponto 3
double Acc4 = 0;//corrente ponto 4
double Acc5 = 0;//corrente ponto 5
double Acc6 = 0;//corrente ponto 6
double Acc7 = 0;//corrente ponto 7
double Acc8 = 0;//corrente ponto 8
double Acc9 = 0;//corrente ponto 9
double Acc10 = 0;//corrente ponto 10
double Acc11 = 0;//corrente ponto 11
double Acc12 = 0;//corrente ponto 12
double Acc13 = 0;//corrente ponro 13

//Configurações de chaveamento
int config1 = 200;
int config2 = 1000;
int config3 = 5000;
int delayy = 200;

//tensão
const int voltagepin = A1;
double Vcc = 0;
double V_out = 0;
double V_in = 0;

//corrente
const int currentPin = A0;
int sensitivity = 87;
int adcValue= 0;
int offsetVoltage = 2577;
double adcVoltage = 0;
double currentValue = 0;

int iniciou = 0;

void setup () {

  Serial.begin(9600);
  while (!Serial) {
    ; // Espera até a porta serial estar pronta
  }
  // TODO: put your setup code here, to run once:
  pinMode(RL1, OUTPUT); //Primeiro relé para as resistências(Isc)
  pinMode(RL2, OUTPUT); //Segundo relé para as resistências
  pinMode(RL3, OUTPUT); //Terceiro relé para as resistências
  pinMode(RL4, OUTPUT); //Quarto relé para as resistências
  pinMode(RL5, OUTPUT); //Quinto relé para as resistências
  pinMode(RL6, OUTPUT); //Sexto relé para as resistências
  pinMode(RL7, OUTPUT); //Sétimo relé para as resistências
  pinMode(RL8, OUTPUT); //Oitavo relé para as resistências
  pinMode(RL9, OUTPUT); //Nono relé para as resistências
  pinMode(RL10, OUTPUT); //Décimo relé para as resistências
  pinMode(RL11, OUTPUT); //Décimo primeiro relé para as resistências
  pinMode(RL12, OUTPUT); //Décimo Segundo relé para as resistências
  pinMode(RL13, OUTPUT); //Décimo Terceiro relé para as resistências(Voc)
  pinMode(RL_forca, OUTPUT); //Relé de força
  pinMode(L_D, INPUT); //Botão de Seleção
  pinMode(LFT, INPUT); //Botão de ir para a esquerda do Menu
  pinMode(RGH, INPUT); //Botão de ir para a direita do Menu
  pinMode(back, INPUT); //Botão de voltar do menu
  digitalWrite(RL_forca, LOW);
   
}

void loop() {
  if (iniciou == 0){
    lcd.init();
    lcd.backlight();
    lcd.setCursor(3,0);
    lcd.print("Tracador de ");
    lcd.setCursor(4,1);
    lcd.print("Curva I-V");
    delay(1500);
    iniciou = 1;
  }
  switch (menu()){
    case 0:
      Tracar_curva();
      break;
    case 1:
      Mostrar_dados();
      break;
    case 2:
      AlterarValor(2);
      break;
    case 3:
      AlterarValor(1);
      break;
    case 4:
      switch (AlterarDelay()){
        case 0:
          config_delay(1);
          break;
        case 1:
          config_delay(2);
          break;
        case 2:
          config_delay(3);
          break;
      }
      break;
  }
}

bool confirmarSaida(int salvar) {
  int opcao = 0; // 0 = Não, 1 = Sim
  lcd.clear();

  while (true) {
    lcd.setCursor(0, 0);
    if (salvar == 0){
      lcd.print("Deseja Sair?");
    }
    if (salvar == 1){
      lcd.print("Deseja Salvar?");
    }
    lcd.setCursor(0, 1);
    if (opcao == 0) {
      lcd.print(">Nao   Sim");
    } else {
      lcd.print(" Nao  >Sim");
    }

    // ESQUERDA
    if (digitalRead(LFT)) {
      delay(50);
      if (digitalRead(LFT)) {
        opcao = 0;
        while (digitalRead(LFT)); // espera soltar
      }
    }

    // DIREITA
    if (digitalRead(RGH)) {
      delay(50);
      if (digitalRead(RGH)) {
        opcao = 1;
        while (digitalRead(RGH));
      }
    }

    // SELECT confirma
    if (digitalRead(L_D)) {
      delay(50);
      if (digitalRead(L_D)) {
        while (digitalRead(L_D));
        return opcao == 1; // true = sair
      }
    }
  }
}
void Tracar_curva(){

  if (Voc != 0 && Isc != 0 && Voc <= 28 && Isc <= 10){
    digitalWrite(RL_forca, HIGH); //Aciona o relé de alimentação das cargas
    Serial.println("I");
    delay(delayy);
    Chaveamento(RL1,1);//1° Chaveamento
    Chaveamento(RL2,2);//2° Chaveamento
    Chaveamento(RL3,3);//3° Chaveamento
    Chaveamento(RL4,4);//4° Chaveamento
    Chaveamento(RL5,5);//5° Chaveamento
    Chaveamento(RL6,6);//6° Chaveamento
    Chaveamento(RL7,7);//7° Chaveamento
    Chaveamento(RL8,8);//8° Chaveamento
    Chaveamento(RL9,9);//9° Chaveamento
    Chaveamento(RL10,10);//10° Chaveamento
    Chaveamento(RL11,11);//11° Chaveamento
    Chaveamento(RL12,12);//12º Chaveamento
    Chaveamento(RL13,13);//13º Chaveamento
    delay(delayy);
    Serial.println("T");
    digitalWrite(RL_forca, LOW); //Desliga o relé de alimentação das cargas
  }
  if(Voc > 28 || Isc > 10){
    lcd.clear();
    lcd.setCursor(2,0);
    lcd.print("!!! Erro !!!");
    lcd.setCursor(0,1);
    lcd.print("Voc<=28, Isc<=10");
    delay(2000);
  }
  if (Voc == 0 || Isc == 0){
    lcd.clear();
    lcd.setCursor(3,0);
    lcd.print("DADOS NAO");
    lcd.setCursor(1,1);
    lcd.print("CONFIGURADOS!");
    delay(2000);
  }
}

byte Mostrar_dados(){
  int opt1 = 0;
  const int maxOpt1 = 13;
  bool key1 = false;
  lcd.clear();

  //while(!digitalRead(back)){
  while(true){
    if (digitalRead(back)) {
      delay(50);
      if (digitalRead(back)) {
        while (!digitalRead(back)); // espera soltar

        if (confirmarSaida(0)) {
          return opt1; // sai da função
        }

        lcd.clear(); // volta pro menu
      }
    }

    if (key1 && digitalRead(RGH)){
      lcd.clear();
      opt1++;
    }
    if (key1 && digitalRead(LFT)){
      lcd.clear();
      opt1--;
    }
    switch(opt1){
      case 0:
        printLCD(Vcc1,Acc1,opt1+1,false);
        break;
      case 1:
        printLCD(Vcc2,Acc2,opt1+1,false);
        break;
      case 2:
        printLCD(Vcc3,Acc3,opt1+1,false);
        break;
      case 3:
        printLCD(Vcc4,Acc4,opt1+1,false);
        break;
      case 4:
        printLCD(Vcc5,Acc5,opt1+1,false);
        break;
      case 5:
        printLCD(Vcc6,Acc6,opt1+1,false);
        break;
      case 6:
        printLCD(Vcc7,Acc7,opt1+1,false);
        break;
      case 7:
        printLCD(Vcc8,Acc8,opt1+1,false);
        break;
      case 8:
        printLCD(Vcc9,Acc9,opt1+1,false);
        break;
      case 9:
        printLCD(Vcc10,Acc10,opt1+1,false);
        break;
      case 10:
        printLCD(Vcc11,Acc11,opt1+1,false);
        break;
      case 11:
        printLCD(Vcc12,Acc12,opt1+1,false);
        break;
      case 12:
        printLCD(Vcc13,Acc13,opt1+1,false);
        break;
      case maxOpt1:
        opt1=0;
        break;
      case -1:
        opt1 = maxOpt1 - 1;
        break;
    }
    //trava dos botões
    key1 = true;
    if(digitalRead(LFT) || digitalRead(RGH)) key1 = false;
    delay(90);
  }
  return opt1;
}

byte menu(){
  int opt = 0;
  const int maxOpt = 5;
  bool key = false;
  lcd.clear();

  while(!digitalRead(L_D)){
    lcd.setCursor(2,0);
    lcd.print("< ESCOLHA >");
    if (key && digitalRead(RGH)){
      lcd.clear();
      opt++;
    }
    if (key && digitalRead(LFT)){
      lcd.clear();
      opt--;
    }
    switch(opt){
      case 0:
        lcd.setCursor(2,1);
        lcd.print("TRACAR CURVA");
        break;
      case 1:
        lcd.setCursor(2,1);
        lcd.print("Mostrar Dados");
        break;
      case 2:
        lcd.setCursor(3,1);
        lcd.print("Alterar Voc");
        break;
      case 3:
        lcd.setCursor(3,1);
        lcd.print("Alterar Isc");
        break;
      case 4:
        lcd.setCursor(3,1);
        lcd.print("Velocidade");
        break;
      case maxOpt:
        opt=0;
        break;
      case -1:
        opt = maxOpt - 1;
        break;
    }
    //trava dos botões
    key = true;
    if(digitalRead(LFT) || digitalRead(RGH)) key = false;
    delay(90);
  }
  return opt;
}

void printLCD(float tensao, float corrente,int point,bool limpatela){
  if (limpatela == true){
    lcd.clear();
  }
  lcd.setCursor(0,0);
  lcd.print("I(");
  lcd.print(point);
  lcd.print("): ");
  lcd.print(corrente);
  lcd.print("A");
  lcd.setCursor(0,1);
  lcd.print("V(");
  lcd.print(point);
  lcd.print("): ");
  lcd.print(tensao);
  lcd.print("V");
}

void printSerial(float tensao, float corrente){
  Serial.print("V=");
  Serial.print(tensao);
  Serial.print(",I=");
  Serial.println(corrente);
}

double lerCorrente(){
  adcValue = analogRead(currentPin); //corrente
  adcVoltage = (adcValue / 1024.0) * 5000;//corrente
  return ((adcVoltage - offsetVoltage) / sensitivity); // Corrente calculada
}

double lerTensao(){
  Vcc = analogRead(voltagepin);//tensao
  Serial.print("Tensão lida");
  Serial.println(Vcc);
  V_out = (Vcc * 5.0) / 1023.0; // Converte para tensão
  return V_out * 11.29; // Fator de escala
}

void Chaveamento(int pin, int QualRele){
  V_in = lerTensao();
  if (V_in <= 28){
    digitalWrite(pin, HIGH);
    delay(delayy);
    currentValue = lerCorrente();//corrente
    //V_in = lerTensao();
    if (pin == RL13){currentValue = 0;}
    if (pin == RL1){V_in = 0;}
    printLCD(V_in,currentValue,QualRele,true);
    digitalWrite(pin,LOW);
    printSerial(V_in, currentValue);
    if(pin == RL1){
      Acc1 = currentValue;
      Vcc1 = 0;
    }
    if(pin == RL2){
      Acc2 = currentValue;
      Vcc2 = V_in;
    }
    if(pin == RL3){
      Acc3 = currentValue;
      Vcc3 = V_in;
    }
    if(pin == RL4){
      Acc4 = currentValue;
      Vcc4 = V_in;
    }
    if(pin == RL5){
      Acc5 = currentValue;
      Vcc5 = V_in;
    }
    if(pin == RL6){
      Acc6 = currentValue;
      Vcc6 = V_in;
    }
    if(pin == RL7){
      Acc7 = currentValue;
      Vcc7 = V_in;
    }
    if(pin == RL8){
      Acc8 = currentValue;
      Vcc8 = V_in;
    }
    if(pin == RL9){
      Acc9 = currentValue;
      Vcc9 = V_in;
    }
    if(pin == RL10){
      Acc10 = currentValue;
      Vcc10 = V_in;
    }
    if(pin == RL11){
      Acc11 = currentValue;
      Vcc11 = V_in;
    }
    if(pin == RL12){
      Acc12 = currentValue;
      Vcc12 = V_in;
    }
    if(pin == RL13){
      Acc13 = 0;
      Vcc13 = V_in;
    }
  }else{
    lcd.clear();
    lcd.setCursor(2,0);
    lcd.print("!! ALARME !!");
    lcd.setCursor(2,1);
    lcd.print("SOBRETENSAO");
    delay(2000);
    lcd.clear();
    lcd.setCursor(2,0);
    lcd.print("!! ALARME !!");
    lcd.setCursor(3,1);
    lcd.print("Voc > 28 V");
    delay(2000);
  }

}

byte AlterarValor(int tipo) {
  int entrada = 0;
  float valorAtual = (tipo == 1) ? Isc : Voc;
  int cursorPos = 6;
  bool editando = true;
  bool refreshDisplay = true; // Flag para controle de atualização
  
  // Decompor o valor
  int parteInteira = (int)valorAtual;
  int parteDecimal = (int)((valorAtual - parteInteira) * 100);
  
  int dez = parteInteira / 10;
  int uni = parteInteira % 10;
  int dec = parteDecimal / 10;
  int cen = parteDecimal % 10;

  while(editando) {
    // Atualiza o display apenas quando necessário
    if(refreshDisplay) {
      lcd.clear();
      if(tipo == 1) {
        lcd.print("Ajustar Corrente");
        lcd.setCursor(0, 1);
        lcd.print("Isc = ");
      } else {
        lcd.print("Ajustar Tensao");
        lcd.setCursor(0, 1);
        lcd.print("Voc = ");
      }
      
      lcd.print(dez);
      lcd.print(uni);
      lcd.print(".");
      lcd.print(dec);
      lcd.print(cen);
      lcd.print((tipo == 1) ? "A" : "V");
      
      lcd.setCursor(cursorPos, 1);
      lcd.blink();
      refreshDisplay = false;
    }

    // Controle dos botões
    if(digitalRead(L_D) == HIGH) {
      delay(100);
      if (entrada == 0){
        cursorPos = 6;
        lcd.setCursor(cursorPos, 1);
        entrada = 1;
      }
      if(digitalRead(L_D) == HIGH) {
        cursorPos++;
        if(cursorPos == 8) cursorPos++;
        if(cursorPos > 10) {
          lcd.noBlink();

          if (confirmarSaida(1)) {
            editando = false; // salva e sai
          } else {
            cursorPos = 6; // volta pro início da edição
            refreshDisplay = true;
          }
        }
        refreshDisplay = true;
      }
      while(digitalRead(L_D) == HIGH);
    }
    
    if(digitalRead(RGH) == HIGH) {
      delay(50);
      if(digitalRead(RGH) == HIGH) {
        switch(cursorPos) {
          case 6: dez = (dez < 9) ? dez + 1 : 0; break;
          case 7: uni = (uni < 9) ? uni + 1 : 0; break;
          case 9: dec = (dec < 9) ? dec + 1 : 0; break;
          case 10: cen = (cen < 9) ? cen + 1 : 0; break;
        }
        refreshDisplay = true;
      }
      while(digitalRead(RGH) == HIGH);
    }
    
    if(digitalRead(LFT) == HIGH) {
      delay(50);
      if(digitalRead(LFT) == HIGH) { 
        switch(cursorPos) {
          case 6: dez = (dez > 0) ? dez - 1 : 9; break;
          case 7: uni = (uni > 0) ? uni - 1 : 9; break;
          case 9: dec = (dec > 0) ? dec - 1 : 9; break;
          case 10: cen = (cen > 0) ? cen - 1 : 9; break;
        }
        refreshDisplay = true;
      }
      while(digitalRead(LFT) == HIGH);
    }

    if(digitalRead(back) == HIGH) {
      delay(50);
      if(digitalRead(back) == HIGH) {
        lcd.noBlink();
        if (confirmarSaida(0)) {
          editando = false;
          return 1; // sai sem salvar
        } else {
          cursorPos = 6;
          refreshDisplay = true; // volta pra edição
        }
      }
      while(digitalRead(back) == HIGH);
    }
    delay(10);
  }

  // Atualiza o valor final
  float novoValor = (dez * 10) + uni + (dec * 0.1) + (cen * 0.01);
  if(tipo == 1) Isc = novoValor;
  else Voc = novoValor;
  
  lcd.noBlink();
  return 1;
}

void config_delay(int nmr_config){
  if (nmr_config == 1){
    delayy = config1;
  }
  if (nmr_config == 2){
    delayy = config2;
  }
  if (nmr_config == 3){
    delayy = config3;
  }
}


byte AlterarDelay(){
  int opt5 = 0;
  const int maxOpt5 = 3;
  bool key5 = false;
  lcd.clear();

  //while(!digitalRead(back)){
  while(true){
    if (digitalRead(back)) {
      delay(50);
      if (digitalRead(back)) {
        while (!digitalRead(back)); // espera soltar

        if (confirmarSaida(1)) {
          return opt5; // sai da função
        }

        lcd.clear(); // volta pro menu
      }
    }
    lcd.setCursor(0,0);
    lcd.print("Temp-Chaveamento");
    if (key5 && digitalRead(RGH)){
      lcd.clear();
      opt5++;
    }
    if (key5 && digitalRead(LFT)){
      lcd.clear();
      opt5--;
    }
    switch(opt5){
      case 0:
        lcd.setCursor(0,1);
        lcd.print("Config 1 = 0.2s");
        break;
      case 1:
        lcd.setCursor(0,1);
        lcd.print("Config 2 = 1s");
        break;
      case 2:
        lcd.setCursor(0,1);
        lcd.print("Config 3 = 5s");
        break;
      case maxOpt5:
        opt5=0;
        break;
      case -1:
        opt5 = maxOpt5 - 1;
        break;
    }
    //trava dos botões
    key5 = true;
    if(digitalRead(LFT) || digitalRead(RGH)) key5 = false;
    delay(90);
  }
  return opt5;
}
