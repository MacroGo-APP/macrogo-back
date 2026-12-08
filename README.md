# Ⓜ️ MacroGo 🍴

Aplicativo full-stack para acompanhamento nutricional: contagem de macronutrientes com inteligência artificial, metas diárias e controle de hidratação.

O sistema é composto por uma API RESTful em **Python/Django** e um aplicativo móvel em **React Native com Expo**.

> Os dois repositórios são **públicos**. Leia a seção [Segurança](#-segurança-repositórios-públicos) antes de publicar qualquer alteração.

---

## ✨ Funcionalidades

* **Registro de refeições por texto livre:** você escreve "2 fatias de pão e 1 banana" e a IA (Gemini) identifica os alimentos, que são consultados na base USDA para calcular calorias, proteínas, carboidratos e gorduras.
* **Metas diárias personalizadas:** calculadas a partir de peso, altura, idade, nível de atividade e objetivo, com adicionais para dias de treino e cárdio.
* **Metas congeladas por dia:** alterar as metas (macros, treino, peso, água) só vale **de hoje em diante**. Os dias que já passaram mantêm as metas da época e não podem ter Treino/Cárdio alterados.
* **Hidratação:** meta de água calculada para você, com botões rápidos e modo **Remover** para corrigir lançamentos errados (nunca fica abaixo de zero).
* **Login persistente:** o app entra direto se já houver sessão salva e só pede login de novo se você sair pelo Perfil.
* Calendário semanal, histórico por dia e *pull-to-refresh* na Home.

---

## 🛠 Tecnologias

**Back-end**
* Python 3.12 e Django 6.0
* Django REST Framework
* PostgreSQL
* IA: **Gemini API**
* Tabela nutricional: **USDA FoodData Central** (gratuita e sem restrição de IP)

**Front-end (mobile)**
* React Native 0.88 e **Expo SDK 58** (Expo Router)
* NativeWind (Tailwind), Reanimated e AsyncStorage

**Infraestrutura (100% gratuita)**
* [Render](https://render.com): API com Gunicorn e WhiteNoise
* [Neon](https://neon.tech): PostgreSQL gerenciado
* [Expo EAS](https://expo.dev): geração do APK Android

---

## 📁 Repositórios

| Repositório | Conteúdo |
|---|---|
| `macrogo-back` | API Django (`core/`, `macrogo/`, `build.sh`, `render.yaml`) |
| `macrogo-front` | App Expo (`src/app`, `src/components`, `src/constants/config.js`) |

---

## 🔑 Chaves de API

| Serviço | Onde obter | Variável |
|---|---|---|
| Gemini (IA) | [Google AI Studio](https://aistudio.google.com/) | `GEMINI_KEY` |
| USDA FoodData Central | [fdc.nal.usda.gov/api-key-signup](https://fdc.nal.usda.gov/api-key-signup) | `USDA_API_KEY` |

> Sem `USDA_API_KEY` o sistema usa a `DEMO_KEY`, que tem limite baixo de requisições. Use a sua.
> `GEMINI_API_KEY` também é aceito como nome alternativo da chave do Gemini.

---

## 🔒 Segurança (repositórios públicos)

Como o código é público, siga estas regras:

* **Nunca** envie o arquivo `.env` ao GitHub (ele já está no `.gitignore` do back-end). Use apenas o `.env.exemple`, com valores falsos.
* Todas as chaves reais (`SECRET_KEY`, `DATABASE_URL`, `GEMINI_KEY`, `USDA_API_KEY`) ficam **somente** nas variáveis de ambiente do Render.
* Se alguma chave aparecer em um commit, mesmo que apagado depois, **gere uma nova** no serviço de origem. O histórico do Git continua público.
* Em produção use `DEBUG=False`. Defina também `ALLOWED_HOSTS` com o domínio do Render (por exemplo `macrogo-api.onrender.com`). Se não for definida, o padrão é `*`.
* No front-end, o `.gitignore` cobre `*.jks`, `*.p12` e `*.key`. Considere adicionar também `.env` e `.env.*`.

**Limitações conhecidas da API (a melhorar):**
* O login devolve apenas o `user_id`, e os demais endpoints recebem esse `user_id` do cliente, sem token. Qualquer pessoa que descubra o ID de outro usuário poderia acessar os dados dele. Para uso além de um projeto acadêmico, implemente autenticação por token (JWT ou `TokenAuthentication` do DRF).
* O CORS está liberado para qualquer origem (`CORS_ALLOW_ALL_ORIGINS = True`).

---

## ☁️ Deploy em produção (Render + Neon)

### 1. Banco de dados (Neon)
1. Crie uma conta em [neon.tech](https://neon.tech) e um projeto Postgres.
2. Em **Connect**, desmarque *Connection pooling* e copie a connection string (`postgresql://...?sslmode=require`).

### 2. Back-end (Render)
1. No Render, clique em **New → Web Service** e conecte o repositório `macrogo-back`.
2. Configure:
   * **Build Command:** `bash build.sh`
   * **Start Command:** `gunicorn macrogo.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
   * **Instance Type:** Free
3. Adicione as variáveis de ambiente:

| Chave | Valor |
|---|---|
| `PYTHON_VERSION` | `3.12.8` |
| `DEBUG` | `False` |
| `SECRET_KEY` | string longa e aleatória |
| `ALLOWED_HOSTS` | `seu-servico.onrender.com` |
| `DATABASE_URL` | connection string do Neon |
| `GEMINI_KEY` | chave do Gemini |
| `USDA_API_KEY` | chave do USDA |

O `build.sh` instala as dependências, coleta os arquivos estáticos, aplica as migrações e popula os dias da semana. Cada `git push` na branch principal dispara um novo deploy.

4. Teste abrindo `https://SEU-SERVICO.onrender.com/api/login/`. A mensagem *"Método GET não é permitido"* indica que a API está no ar.

> ⏱️ **Plano gratuito do Render:** o serviço "dorme" após cerca de 15 minutos sem uso, e a primeira requisição pode levar de 30 a 60 segundos. O app já "acorda" o servidor ao abrir. Para manter ele sempre ativo, crie um monitor gratuito no [UptimeRobot](https://uptimerobot.com) apontando para `/api/login/` a cada 5 minutos.

---

## 💻 Ambiente local

### 1. Pré-requisitos
* Python 3.10+ e Node.js 20+.
* PostgreSQL local (ou via Docker, com o `docker-compose.yml` do back-end).
* **Expo Go SDK 58** no celular (Play Store/App Store). Se a loja ainda estiver em outra versão, no Android baixe o APK correto em [expo.dev/go](https://expo.dev/go).
* Chaves do Gemini e do USDA.

### 2. Back-end (Django)

Na pasta `macrogo-back`:

```bash
python -m venv venv

# Windows:
.\venv\Scripts\activate
# Linux/Mac:
# source venv/bin/activate

pip install -r requirements.txt
```

Crie o arquivo `.env` na raiz do back-end (junto do `manage.py`), com base no `.env.exemple`:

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

Suba o banco e o servidor:

```bash
docker compose up -d                 # PostgreSQL local (opcional)
python manage.py migrate
python manage.py popular_dias
python manage.py runserver 0.0.0.0:8000
```

### 3. Front-end (Expo)

Na pasta `macrogo-front`:

```bash
npm install
npx expo install --check
```

> O projeto inclui um `.npmrc` com `legacy-peer-deps=true`. Ele evita um conflito de peer dependency do npm com o `datetimepicker` (que declara `react-native-windows` como dependência opcional).

Configure a API em `src/constants/config.js`:

```javascript
// URL da API em produção (Render)
const PROD_URL = 'https://SEU-SERVICO.onrender.com';

// Para testar com o servidor local, use true e ajuste o IP
const USE_LOCAL = false;
const SERVER_IP = '192.168.X.X'; // IPv4 do PC (ipconfig / ifconfig)
const PORT = '8000';

export const API_URL = USE_LOCAL ? `http://${SERVER_IP}:${PORT}` : PROD_URL;
```

* **API do Render:** mantenha `USE_LOCAL = false` e preencha `PROD_URL`. Não precisa de IP nem de Wi-Fi compartilhado com o PC.
* **Servidor local:** `USE_LOCAL = true`, com celular e PC na mesma rede Wi-Fi e a porta 8000 liberada no firewall.

Rode o app:

```bash
npm start            # equivale a: npx expo start -c
```

Escaneie o QR Code com o Expo Go. Se o celular não encontrar o PC na rede, faça `npx expo login` (conta gratuita) e use o túnel:

```bash
npm run tunnel
```

---

## 📱 Gerando o APK (Android)

Com o APK o app é instalado direto no celular, sem Expo Go e sem depender do computador.

```bash
npm install -g eas-cli
eas login
eas init
eas build -p android --profile preview
```

* `eas init` cria o projeto na **sua** conta Expo e grava o `projectId` no `app.json`. Se você clonou o repositório, troque ou remova o `owner` e o `projectId` que pertencem aos autores originais.
* O perfil `preview` (em `eas.json`) gera um arquivo **APK**.
* Ao terminar, o terminal mostra um link para baixar e instalar o APK.
* O ícone e o nome "MacroGo" aparecem no APK. O Expo Go sempre exibe o próprio ícone.

---

## ❓ Problemas comuns

| Sintoma | Causa provável e solução |
|---|---|
| "Projeto incompatível com a versão do Expo Go" | O Expo Go precisa ser SDK 58. Atualize na loja ou instale o APK em expo.dev/go |
| `npm install` com erro `ERESOLVE` | Use o `.npmrc` do projeto (`legacy-peer-deps=true`) ou rode `npm install --legacy-peer-deps` |
| `Unable to resolve "react-native/asset-registry"` | `react-native` ficou em versão antiga. Apague `node_modules` e `package-lock.json` e rode `npm install` |
| Login demora na primeira vez | Servidor do Render acordando. Aguarde até 1 minuto ou configure o UptimeRobot |
| `Bad Request (400)` na API | Confira `ALLOWED_HOSTS` no Render |
| Macros zerados ou estranhos | Alimento não encontrado no USDA. O app usa a estimativa do Gemini como alternativa |
| Erro de banco no deploy | `DATABASE_URL` incompleta (falta `?sslmode=require`) |
| Celular não conecta ao PC | Use `npm run tunnel` ou deixe a rede do Windows como **Privada** |

---

### 👨‍💻 Desenvolvido por
**[Elder Bruno](https://github.com/veraxqy) & [Pedro Vitor](https://github.com/PVeeeeeee)**
