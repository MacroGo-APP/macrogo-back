# Ⓜ️ MacroGo 🍴

Aplicativo full-stack para acompanhamento nutricional, contagem de macronutrientes e inteligência artificial.

O sistema é composto por uma API RESTful construída em Python/Django e um aplicativo móvel desenvolvido em React Native com Expo.

---

## 🛠 Tecnologias Utilizadas

**Back-end:**
* Python 3.x & Django 6.0
* Django REST Framework
* PostgreSQL
* Integração com IA: **Gemini API**
* Integração de Tabela Nutricional: **USDA FoodData Central** (gratuita, sem restrição de IP)

**Front-end (Mobile):**
* React Native & Expo SDK 54 (Expo Router)
* AsyncStorage para persistência de sessão

**Infraestrutura (100% gratuita):**
* [Render](https://render.com) (hospedagem da API com Gunicorn + WhiteNoise)
* [Neon](https://neon.tech) (PostgreSQL gerenciado)
* [Expo EAS](https://expo.dev) (geração do APK Android)

---

## 🔑 Chaves de API necessárias

| Serviço | Onde obter | Variável |
|---|---|---|
| Gemini (IA) | [Google AI Studio](https://aistudio.google.com/) | `GEMINI_KEY` |
| USDA FoodData Central | [fdc.nal.usda.gov/api-key-signup](https://fdc.nal.usda.gov/api-key-signup) | `USDA_API_KEY` |

> Sem a `USDA_API_KEY` o sistema usa a chave `DEMO_KEY`, que tem limite muito baixo de requisições. Use a sua.
> `GEMINI_API_KEY` também é aceito como nome alternativo da chave do Gemini.

---

## ☁️ Deploy em Produção (Render + Neon)

### 1. Banco de dados (Neon)
1. Crie uma conta em [neon.tech](https://neon.tech) e um projeto Postgres.
2. Em **Connect**, desmarque *Connection pooling* e copie a connection string (`postgresql://...?sslmode=require`).

### 2. Back-end (Render)
1. Suba a pasta do back-end para um repositório no GitHub (o `.env` não deve ser enviado).
2. No Render, clique em **New → Web Service**, conecte o repositório e configure:
   * **Build Command:** `bash build.sh`
   * **Start Command:** `gunicorn macrogo.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
   * **Instance Type:** Free
3. Adicione as variáveis de ambiente:

| Chave | Valor |
|---|---|
| `PYTHON_VERSION` | `3.12.8` |
| `DEBUG` | `False` |
| `SECRET_KEY` | string longa e aleatória |
| `DATABASE_URL` | connection string do Neon |
| `GEMINI_KEY` | chave do Gemini |
| `USDA_API_KEY` | chave do USDA |

O `build.sh` instala as dependências, coleta os arquivos estáticos, aplica as migrações e popula os dias da semana automaticamente.

4. Teste abrindo `https://SEU-SERVICO.onrender.com/api/login/`. A mensagem *"Método GET não é permitido"* indica que a API está no ar.

> ⏱️ **Plano gratuito do Render:** o serviço "dorme" após cerca de 15 minutos sem uso e a primeira requisição pode levar de 30 a 60 segundos. Para evitar, crie um monitor gratuito no [UptimeRobot](https://uptimerobot.com) apontando para `/api/login/` a cada 5 minutos.

---

## 💻 Configuração do Ambiente Local

Caso queira modificar o código e rodar o projeto na sua máquina.

### 1. Pré-requisitos
* Python 3.10+ e Node.js instalados.
* PostgreSQL rodando localmente (ou via Docker com o `docker-compose.yml` do projeto).
* App **Expo Go (SDK 54)** instalado no celular. No Android, baixe a versão correta em [expo.dev/go](https://expo.dev/go) escolhendo **SDK 54**.
* Chaves de API do Gemini e do USDA (veja a seção acima).

### 2. Back-end (Django)

Na pasta do back-end (`macrogo-back`):

```bash
# Crie o ambiente virtual
python -m venv venv

# Ative (Windows):
.\venv\Scripts\activate
# Ative (Linux/Mac):
# source venv/bin/activate

# Instale as dependências
pip install -r requirements.txt
```

**Variáveis de Ambiente (.env):**
Crie um arquivo `.env` na raiz do back-end (junto do `manage.py`):

```env
SECRET_KEY=sua_secret_key_aqui
DEBUG=True

# Banco local (use estas variáveis OU a DATABASE_URL abaixo)
DB_NAME=macrogo_db
DB_USER=root
DB_PASSWORD=root
DB_HOST=localhost
DB_PORT=5432

# Opcional: se definida, substitui as variáveis DB_*
# DATABASE_URL=postgresql://user:pass@host/dbname?sslmode=require

# APIs externas
GEMINI_KEY=sua_chave_do_google_gemini
USDA_API_KEY=sua_chave_do_usda
```

**Rodando o banco e o servidor:**
```bash
# 1. Certifique-se de que o PostgreSQL está rodando
#    (Docker: docker compose up -d)

# 2. Aplique as migrações e popule os dias da semana
python manage.py migrate
python manage.py popular_dias

# 3. Rode o servidor com a porta aberta para a rede local
python manage.py runserver 0.0.0.0:8000
```

---

### 3. Front-end (App Expo)

Na pasta do front-end (`macrogo-front`):

```bash
npm install
npx expo install react-native-worklets
```

**Apontando para a API:**
Edite `src/constants/config.js`:

```javascript
// URL da API em produção (Render)
const PROD_URL = 'https://SEU-SERVICO.onrender.com';

// Para testar com o servidor local, use true e ajuste o IP
const USE_LOCAL = false;
const SERVER_IP = '192.168.X.X'; // IPv4 do PC (ipconfig / ifconfig)
const PORT = '8000';

export const API_URL = USE_LOCAL ? `http://${SERVER_IP}:${PORT}` : PROD_URL;
```

* **Usando a API do Render:** mantenha `USE_LOCAL = false` e preencha `PROD_URL`. Não precisa de IP nem de Wi-Fi compartilhado com o PC para falar com a API.
* **Usando o servidor local:** `USE_LOCAL = true`, com o celular e o PC na mesma rede Wi-Fi e a porta 8000 liberada no firewall.

**Rodando o App:**
```bash
npx expo start -c
```
Escaneie o QR Code com o Expo Go (SDK 54).

Se o celular não encontrar o PC na rede, faça `npx expo login` (conta gratuita) e use o túnel:
```bash
npx expo start --tunnel -c
```

---

## 📱 Gerando o APK (Android)

Com o APK, o app é instalado direto no celular, sem Expo Go e sem depender do computador.

```bash
npm install -g eas-cli
eas login
eas init
eas build -p android --profile preview
```

* `eas init` cria o projeto na sua conta Expo e grava o `projectId` no `app.json`.
* O perfil `preview` (em `eas.json`) gera um arquivo **APK**.
* Ao terminar, o terminal mostra um link para baixar o APK e instalar no celular.

---

## ❓ Problemas comuns

| Sintoma | Causa provável |
|---|---|
| "Projeto incompatível com a versão do Expo Go" | Expo Go com SDK diferente de 54. Instale o correto em expo.dev/go |
| App fica em "Validando sessão..." | Servidor do Render dormindo; aguarde ou configure o UptimeRobot |
| `Bad Request (400)` na API | Confira a variável `ALLOWED_HOSTS` (se não definida, o padrão é `*`) |
| Macros zerados ou estranhos | Alimento não encontrado no USDA; o app usa a estimativa do Gemini |
| Erro de banco no deploy | `DATABASE_URL` incompleta (falta `?sslmode=require`) |

---

### 👨‍💻 Desenvolvido por
**[Elder Bruno](https://github.com/veraxqy) & [Pedro Vitor](https://github.com/PVeeeeeee)**
