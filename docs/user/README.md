# Yusri: user guide

> For families using Yusri. [Back to the README](../../README.md) · **English** · [Deutsch](README.de.md)

Yusri keeps track of what your family buys and has at home. It runs on one computer in your home, and nothing leaves it unless you switch on a [connected feature](#connected-features).

```mermaid
flowchart LR
  A["📷 Photograph a receipt"] --> B["Yusri reads it"] --> C["✏️ You check it"] --> D["💾 Save"] --> E["📦 Stock and purchases"]
```

## Contents

- [Install Yusri](#install-yusri)
- [Start](#start)
- [Scan a receipt](#scan-a-receipt)
- [Stock](#stock)
- [Ask Yusri](#ask-yusri)
- [Two languages](#two-languages)
- [Reminders](#reminders)
- [Shopping](#shopping)
- [Calendar and tasks](#calendar-and-tasks)
  - [Calendar on the phones](#calendar-on-the-phones)
  - [Import a plan](#import-a-plan)
- [Routines](#routines)
- [Children](#children)
- [Bin collection](#bin-collection)
- [Contracts](#contracts)
- [Statistics](#statistics)
- [Purchases](#purchases)
- [Import market data](#import-market-data)
- [More](#more)
  - [HTTPS (optional)](#https-optional)
  - [Connected features](#connected-features)
  - [Home extras](#home-extras)
- [AI model](#ai-model)
- [Backups, and taking your home elsewhere](#backups-and-taking-your-home-elsewhere)
- [If something goes wrong](#if-something-goes-wrong)

## Install Yusri

**One computer is enough.** You install Yusri once, on one computer that stays on at home, and it runs everything there, the AI too. Phones and tablets need nothing installed. Everything else (Docker, an AI server, a second backup folder) is optional.

**What the computer needs**

| | |
|---|---|
| System | Mac, Linux or Windows |
| Memory | 16 GB is best. 8 GB works: Yusri then picks a smaller model, and without a graphics chip a receipt takes a few minutes (about 6 on an 8 GB Linux laptop). An AI server on your network makes that faster |
| Free disk space | At least 5 GB |
| Internet | For installing and downloading the AI model. After that, Yusri runs without it, except the optional connected features |

**What to install**

| Tool | Why | Mac | Linux | Windows |
|---|---|---|---|---|
| Ollama | Runs the AI on your computer | Download from [ollama.com/download](https://ollama.com/download) and open it once | `curl -fsSL https://ollama.com/install.sh \| sh` | Download from [ollama.com/download](https://ollama.com/download) and open it once |
| uv | Sets up Yusri and Python for you | `curl -LsSf https://astral.sh/uv/install.sh \| sh` | The same as Mac | In PowerShell: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` |
| Git | Gets a copy of Yusri | Run `git --version`, and your Mac offers to install it | Your system's package manager | [git-scm.com](https://git-scm.com/downloads) |

After installing these, open a new Terminal or PowerShell window.

**Get Yusri and start it**

```bash
git clone https://github.com/Alswied/yusri.git
cd yusri
```

Then run `./start.sh` on a Mac or Linux, or `start.bat` on Windows. You can also double-click `start.bat`.

The first start sets everything up and downloads the AI model that fits this computer's memory, about 3 GB, so give it some time. The script numbers its steps (1/4 to 4/4) and shows the progress of each slow one, then says **Yusri is running** with the address for phones. If something is missing, the script tells you what and how to get it.

The first time phones connect, your computer may ask about incoming connections. Allow them for private or home networks.

**Linux with a firewall:** if ufw or firewalld is on and keeps phones out, Yusri prints the one command that lets in only your home network when it starts, for example `sudo ufw allow from 192.168.1.0/24 to any port 8080 proto tcp comment 'Yusri'`. It uses your network's real size: many mesh routers hand out a `/22` (192.168.8.0 to 192.168.11.255), and a `/24` rule there shuts out every phone that gets a .69, .70 or .71 address, so Yusri seems to stop working now and then. `ip -4 addr` on the computer shows the size after its address, such as `192.168.8.64/22`. Yusri never changes the firewall itself.

### Ready commands: pick your way

Pick the line that fits, copy its block, and check what you should see. Run everything in Yusri's own folder (the `yusri` folder you cloned). Phones then open the address Yusri prints.

**1. The start script, the usual way** (Mac or Linux; `start.bat` on Windows):

```bash
./start.sh
```

You should see `Yusri is running.` and two addresses, one ending in `:8080`. Stop it with Ctrl+C.

**2. The start script on a port of your own** (when 8080 is taken, for example by another Yusri):

```bash
HOUSEHOLD_PORT=8097 ./start.sh
```

You should see the addresses end in `:8097`. With a firewall on, let in your home network only, in your network's real size:

```bash
sudo ufw allow from 192.168.1.0/24 to any port 8097 proto tcp comment 'Yusri'
```

**3. The start script with the AI on another computer** (that computer runs Ollama with `OLLAMA_HOST=0.0.0.0 ollama serve`):

```bash
OLLAMA_URL=http://192.168.1.50:11434 ./start.sh
```

You should see `The AI model ... is ready on http://192.168.1.50:11434`. Nothing is downloaded here. Both can be combined: `OLLAMA_URL=http://192.168.1.50:11434 HOUSEHOLD_PORT=8097 ./start.sh`. On Windows, `start.bat` still looks for Ollama on this computer: set `OLLAMA_URL` first and ignore its Ollama warning.

Yusri takes that address as its AI server the first time it starts, as long as nothing was chosen yet on the AI model page (More, Settings, AI model): the page then shows the other computer and picks the best model installed there. Whatever you choose on that page later always wins over `OLLAMA_URL`. The address must be one on your home network, and `127.0.0.1`, `localhost`, `host.docker.internal` and `ollama` count as this computer.

A small model cannot translate everything. Translating names into French or Arabic needs the larger `qwen3.5:4b` (about 3.4 GB of memory); with the small `qwen3.5:2b` Yusri says "The AI copied the name instead of translating it" and you type the translation yourself. An AI server with the larger model fixes it.

**4. Docker, with the computer's own Ollama** (Linux; on a Mac or Windows use plain `docker compose up -d --build`):

```bash
cp .env.example .env
nano .env
mkdir -p data
sudo docker compose -f compose.yaml -f compose.host.yaml up -d --build
```

In `.env`, set at least `HOUSEHOLD_ADDRESS` to this computer's address, and `HOUSEHOLD_PORT` for a port of your own. Then check:

```bash
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080/
```

You should see `200` (use your own port). If the container restarts again and again with "unable to open database file", the data folder belongs to root: `sudo chown 1000:1000 data`.

**5. Docker, with Ollama in a second container** (no Ollama on the computer yet):

```bash
cp .env.example .env
echo 'OLLAMA_URL=http://ollama:11434' >> .env
mkdir -p data
sudo docker compose --profile ai up -d --build
sudo docker compose exec ollama ollama pull qwen3.5:2b
```

Use the model that **More → Settings → AI model** recommends for your memory instead of `qwen3.5:2b` if it differs.

**One Ollama, shared, is the normal case.** If Ollama already runs on the computer, every Yusri you start there uses it, and the models it already has are not downloaded again. Two things follow: all of them share the same memory, and **Remove** on the AI model page deletes a model for everyone using that Ollama. To check what is loaded in memory right now:

```bash
ollama ps
```

**Your own Ollama just for this Yusri** is your choice, and it only makes sense if your computer can hold two models in memory at once. Start a second one on another port, in a second terminal, and point Yusri at it:

```bash
OLLAMA_HOST=127.0.0.1:11435 ollama serve
```

```bash
OLLAMA_URL=http://127.0.0.1:11435 ./start.sh
```

It keeps its models in the same folder as the first, so nothing is downloaded twice. To start a home from nothing, see [Starting over](#starting-over).

### Update Yusri

A new version is a new release on the project page. First make a backup: **More → Settings → Data and backup → Make a backup** (up to version 1.2.3: More → Data and backup). Then stop Yusri (press Ctrl+C in the window where it runs), open a terminal in Yusri's folder, run `git pull`, then start it again with `./start.sh` (`start.bat` on Windows). Your data stays in the `data` folder, and before an update that changes how data is stored Yusri saves a copy in `data/backups`. With Docker, see the next section.

### With Docker (optional)

The start script stays the main way. If your computer already runs containers (for example with Dockge), Yusri can run as one more, and Docker then starts it by itself after every restart. Follow the steps in order; every command has its own box to copy.

**What you need:** Docker, about 5 GB of free disk, and one AI: this computer's own Ollama, an Ollama in a second container, or an AI server on your network. On Linux, put `sudo` in front of `docker`, as the boxes below do, unless your user is in the `docker` group. That group gives rights as wide as root over the whole computer, so for a try-out `sudo` is the safer choice. On a Mac or Windows, leave `sudo` out.

**On this page**

- [Part 1. Install: seven steps](#part-1-install-seven-steps)
  [1 Docker](#step-1-install-docker) · [2 Folder](#step-2-open-yusris-folder) · [3 Settings](#step-3-settings) · [4 Data folder](#step-4-make-the-data-folder-yourself) · [5 AI and start](#step-5-choose-where-the-ai-runs-and-start) · [6 Firewall](#step-6-let-phones-in-firewall) · [7 Check](#step-7-check-that-it-works) · [If it does not work](#if-the-install-does-not-work)
- [Part 2. Afterwards (optional)](#part-2-afterwards-optional): [family's one computer](#run-it-as-the-familys-one-computer) · [update](#update-to-a-new-version) · [stop and start](#stop-it-or-start-it-again) · [settings](#docker-settings) · [Dockge](#use-it-in-dockge) · [try a new version](#try-a-new-version-first)

---

#### Part 1. Install: seven steps

##### Step 1. Install Docker
 [Docker Desktop](https://docs.docker.com/desktop/) on a Mac or Windows, Docker Engine on Linux ([install steps](https://docs.docker.com/engine/install/)). Then check it:

```bash
docker compose version
```

It prints a version number.

##### Step 2. Open Yusri's folder
 The `yusri` folder you cloned in [Install Yusri](#install-yusri):

```bash
cd yusri
```

##### Step 3. Settings
 Copy the example file and open it:

```bash
cp .env.example .env
```

```bash
nano .env
```

Set `HOUSEHOLD_ADDRESS` to this computer's address on your home network, such as `192.168.1.20`; Yusri shows it to phones. For a port of your own, set `HOUSEHOLD_PORT` (for example `8097`); the start message and every address Yusri shows then use it. Save with Ctrl+O, Enter, then leave with Ctrl+X. To find the address:

```bash
hostname -I
```

On a Mac it is `ipconfig getifaddr en0` instead.

##### Step 4. Make the data folder yourself
 Do it before the first start:

```bash
mkdir -p data
```

Yusri runs inside the container as user number 1000. If Docker creates the folder instead (as root, which happens under `sudo`), Yusri cannot write in it and restarts again and again with "unable to open database file". If your own user is not number 1000 (`id -u` shows it), or that message appears, give the folder to 1000:

```bash
sudo chown 1000:1000 data
```

##### Step 5. Choose where the AI runs, and start
 Pick **one** case, not two. Each start command builds Yusri from this folder (`--build`), so you never run an old copy left from an earlier try. The first build takes a minute or two.

**Case A. Linux, and Ollama is already on this computer** (you ran the start script before, or installed it). The models it already has show on the AI model page at once, so nothing is downloaded twice. Ollama there lets in only the computer itself, and a container counts as another computer, so Yusri uses the host's network and Ollama stays private:

```bash
sudo docker compose -f compose.yaml -f compose.host.yaml up -d --build
```

**Case B. Mac or Windows, and Ollama is on this computer:**

```bash
docker compose up -d --build
```

**Case C. No Ollama yet: start one in a second container.** It holds no model at first:

```bash
echo 'OLLAMA_URL=http://ollama:11434' >> .env
```

```bash
sudo docker compose --profile ai up -d --build
```

Then open **More → Settings → AI model** and tap **Install** under the model Yusri recommends for your memory (the page shows its size, about 3 GB, and the progress). By hand it is this, with the model's name from that page:

```bash
sudo docker compose exec ollama ollama pull qwen3.5:2b
```

**Case D. The AI runs on another computer of your home network.** Put its address in `.env` first, then start as in case A or B:

```bash
echo 'OLLAMA_URL=http://192.168.1.50:11434' >> .env
```

##### Step 6. Let phones in (firewall)
 The port is open to the whole network. With a firewall on, allow it for your home network only (your network's real size: see "Linux with a firewall" above). On Linux the port goes through the computer's firewall like any program; on a Mac or Windows this step is not needed:

```bash
sudo ufw allow from 192.168.1.0/24 to any port 8080 proto tcp
```

Use your own port if you set one in step 3.

##### Step 7. Check that it works


```bash
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080/
```

You should see `200` (use your own port). Then open `http://192.168.1.20:8080` on a phone, with your own address. **More → Settings → About Yusri** shows the version. If something is wrong, the last lines of Yusri's log say what:

```bash
sudo docker compose logs --tail 30 yusri
```

##### If the install does not work

> [!WARNING]
> **You see:** the container restarts again and again, and the log says "unable to open database file".
>
> **What to do:** the data folder belongs to root. Give it to user 1000, then start again (step 5):
>
> ```bash
> sudo chown 1000:1000 data
> ```

> [!WARNING]
> **You see:** the AI model page says it gets no answer (Linux).
>
> **What to do:** start with case A in step 5, the one with `compose.host.yaml`. The container could not reach the computer's own Ollama otherwise.

> [!WARNING]
> **You see:** phones can't open the address.
>
> **What to do:** allow the port in step 6, and check that `HOUSEHOLD_ADDRESS` in `.env` is this computer's address.

> [!WARNING]
> **You see:** More → Settings → About Yusri shows an older version than you expect.
>
> **What to do:** an image from an earlier try was reused. Start again with `up -d --build`, the line from step 5.

> [!WARNING]
> **You see:** the port is taken.
>
> **What to do:** another program uses 8080. Set `HOUSEHOLD_PORT` in `.env` (step 3) and start again.

> [!TIP]
> **Done.** If step 7 showed `200`, Yusri runs in Docker. Everything below is optional, for later.

---

#### Part 2. Afterwards (optional)

##### Run it as the family's one computer

Docker starts Yusri, and Caddy for HTTPS, by itself after every restart; Ollama starts as its own service (Linux, Ollama on the computer). Stop the start script first, so only one Yusri runs. Put this in the `.env` file:

```bash
HOUSEHOLD_ADDRESS=192.168.1.20                  # this computer on the home network
HOUSEHOLD_TAILSCALE_NAME=                       # with Remote access: this computer's name, such as yusri.tail1234.ts.net
```

Then start it once; from then on it comes back by itself. Caddy shares the computer's network and reaches Yusri directly, so its port 8443 goes through the firewall the same way:

```bash
sudo docker compose -f compose.yaml -f compose.host.yaml --profile https up -d --build
```

Your data stays in the `data` folder, and Caddy keeps its certificates there, so phones that trust Yusri keep trusting it.

##### Update to a new version

Your data stays. Make a backup first (**More → Settings → Data and backup → Make a backup**; up to version 1.2.3: More → Data and backup). Pull the new files, then start again with the same line you started with:

```bash
git pull
```

```bash
sudo docker compose -f compose.yaml -f compose.host.yaml --profile https up -d --build
```

##### Stop it, or start it again

Use the same `-f` and `--profile` words as when you started:

```bash
sudo docker compose down
```

```bash
sudo docker compose up -d
```

##### Docker settings

`compose.yaml` is in Yusri's folder. Set these in a `.env` file beside it, or in your container manager. `.env.example` lists every setting with its default: copy it to `.env` and change what you need. The main ones:

| Setting | What |
|---|---|
| `HOUSEHOLD_ADDRESS` | This computer's address on the home network, such as `192.168.1.20`, so Yusri shows phones the right one |
| `OLLAMA_URL` | Where the AI runs: the host's Ollama (the default), `http://ollama:11434` with the `ai` profile, or an AI server |
| `HOUSEHOLD_DATA` | The data folder on this computer, `./data` unless you change it |
| `TZ` | The family's time zone, `Europe/Berlin` unless you change it. It decides what today is, and the time of entries from calendar files written in another zone |
| `YUSRI_MEMORY`, `OLLAMA_MEMORY` | Memory limits (1 GB and 6 GB), so Yusri can never starve the other containers |

##### Use it in Dockge

Create a new stack, paste the contents of `compose.yaml` and the settings above, and deploy. The image
`ghcr.io/alswied/yusri` may not be published yet: if pulling it fails, build it from Yusri's
folder with `docker compose build`.

##### Try a new version first

`compose.staging.yaml` runs a second Yusri on port 8091 with a copy of the data, so
the real one stays untouched:

```bash
mkdir -p data-staging && cp data/backups/<latest backup>.db data-staging/household.db
YUSRI_TAG=<new tag> docker compose -p yusri-staging -f compose.staging.yaml up -d
# Linux, with Ollama on the computer itself:
HOUSEHOLD_PORT=8091 docker compose -p yusri-staging -f compose.staging.yaml -f compose.host.yaml up -d
```

Open `http://<computer>:8091`, try it, then remove it with `docker compose -p yusri-staging -f compose.staging.yaml down`.

## Start

1. On the computer, open the Terminal, go to the `yusri` folder and run `./start.sh`. On Windows, run `start.bat`.
2. It shows two addresses. Use the one marked **On phones and tablets**.
3. On your phone, connect to the same Wi-Fi and open that address in the browser.
4. Tap your nickname in its colour, or **Add a person**. Nothing to install, and no password. The phone remembers you; to switch, tap your nickname at the top. If it says **Can't reach Yusri**, check the computer is on and the phone is on the home Wi-Fi, then tap **Try again**.

> **Tip:** add the page to your home screen so it opens like an app.

**Every page looks the same:** its title is in the top bar, with **‹** to go back on inner pages. Tapping the tab you're already on keeps the page as it is, such as a question you're typing or Yusri's answer, and only scrolls to the top; on an inner page it goes back to the tab's start. **Help on every page:** tap the ⓘ in the top bar for what the page is for and, on Stock, Shop and Stock translation, what each button does. **Ask Yusri** there shows Yusri's full help on it, on the Home tab, at once and without the AI. So you never need this guide to find out how something works.

## Scan a receipt

```mermaid
flowchart LR
  A["📷 Photo or PDF"] --> B["Yusri reads it<br/>on this computer"]
  B --> C["Code checks<br/>does it add up?"]
  C --> D["✏️ You check<br/>marked lines first"]
  D --> E["💾 Save"]
  E --> F["📦 Stock, purchases,<br/>statistics"]
  D -. "Discard" .-> G["Nothing saved"]
```

1. Tap **Take a photo of a receipt**, or **Choose a photo or PDF**.
2. Wait while Yusri reads it, and keep the page open. The screen says about how long it takes on the computer that
   reads it, from how long your own last receipts took there. Before the first receipt it uses a typical figure: under
   a minute with an AI server or a fast computer, several minutes on a computer without a graphics chip.
   If the AI server doesn't answer, it says this computer is reading it instead, more slowly. The review screen then
   says who read it, for example "Read by this computer (qwen3.5:2b) because the AI server didn't answer".
   If reading fails, the reason stays on the screen with your photo until you tap **Try again** or **Close**.
   The AI reads one thing at a time. If another phone's receipt, booklet page, bin calendar or plan is being read,
   yours waits its turn and the screen says **Waiting for another job…** until it starts.
3. Check the screen against your photo.
   - The running total stays at the bottom, next to **Save**, and changes as you edit.
   - A green tick means the lines add up to the total.
   - A red message means something's missing or wrong.
4. Correct anything, and remove or add lines. The page stays where you are.
   - **Already saved** under a name lists your products with nearly the same name, such as Banane for "BANANE LOSE". Tap one if it's the same product, so it isn't saved twice. Yusri remembers the choice for next time.
   - Typing in **Store** or **Branch or address** offers stores from your saved receipts, each with its address. Tap one to fill in both.
   - A count printed on its own line, such as "2 x 0,39" above the item (Netto) or below it, is filled in under **How many** only if count × price of one is exactly the line's total. Otherwise it stays 1, so check lines you bought more than once.
   - If the lines don't add up, Yusri reads the receipt once more from a sharper picture before showing it. That finds small lines and lines printed close together, and is used only if it then adds up exactly. Such a receipt takes a little longer.
   - A weighed item, such as "0,610 kg * 3,99 €/kg" under or beside the name, is filled in as sold by weight, **0.61 kg**, only if weight × price per kg is the line's total. Otherwise it says 1 piece, so check fruit and vegetables.
5. Open **Add brand, barcode, expiry, note and more** on a line to add details.
6. Tap **Save**. Fields with * are required, and anything missing turns red.

Nothing counts until you save. **Your photo is never stored:** only what you confirm is kept. The one exception is a
choice an admin makes for fine-tuning: [Training data](#training-data-optional).

| You can add | Why it helps |
|---|---|
| Brand and barcode | Tells similar products apart. Yusri fills in barcodes only if the receipt prints them on at least half of its lines |
| In one pack | Compares prices fairly: the price per kilo or litre |
| Expiry and production date | Shows what needs using soon |
| Price terms | Separates normal, member, coupon and discount prices |
| Note | Anything you want to remember |

Yusri remembers your corrections. Next time the same line appears, it's filled in for you. If a receipt looks already saved, Yusri warns you.

Untick **Keep in stock** for anything you won't keep at home, such as a meal out.

**Bottle deposit (Pfand).** A line with Pfand or Leergut gets the category **Bottle deposit** by itself, with a note on the line. It's never put in stock, never suggested as a product and never put on the shopping list. Money back for empties counts the same way. By default both are left out of spending, because the deposit comes back. To count both, or to change the words, go to **More → Settings → Bottle deposit**. The receipt total always stays as printed. You can also pick **Bottle deposit** as the category of any line yourself.

## Stock

**Stock** shows what you have, with amber for items expiring within 14 days and red for expired ones. Tap **−** when you use one and **+** when you have one more. Each tap saves straight away. **−** counts as used, which teaches Yusri your pace, and **+** corrects the count. Use **+** for a wrong count, not for shopping: it records no purchase or price. If you tap **+** by mistake, tap **−** to undo it, and nothing counts as used. Tap an item's name to change it. For what went bad, tap its three dots, then **Thrown away**. Each item has its category under its name, and an expiry date appears there too within 14 days of expiring. Prices are in **More > Products**. This also builds your consumption history.

Tap the **ⓘ** in the top bar of Stock or Shop to see what each button does. To mark something as gone bad, tap the three dots beside it, then **Thrown away**, and say how much: it counts as waste, not as used. Amounts show with at most two decimals, so 1.001 kg shows as 1 kg. **Counted in** is picked from a list: pieces, g, kg, ml, cl or l. Every price or amount box takes one decimal sign, a point in English and a comma in German: the other one turns into it as you type.

### Change a stock item

Tap an item's name to change its name in both languages, quantity, category, unit, note or expiry date. Each batch keeps its own date. Your receipts stay as they were, and a medicine always keeps an expiry date. To change a price, correct the receipt in **Purchases → Purchases**. After saving or cancelling, the list is where you left it.

### Correct a product's details

Open **More > Products**. Its first tab lists every product, including what's used up. Search by name, brand or barcode, then tap one to change its brand, barcode or pack size, as well as everything on the stock form. Past purchases keep what was recorded then. Two products can't share a barcode as their own, but a product is also found by every barcode it was bought or added with.

**Search, sort and select:** on the Stock tab, type in **Search the pantry** to find an item by name, brand, barcode or category. Like every text box, it has a grey ✕ that empties it. **Filter** beside it holds every choice: what to show (**All**, expiring soon, **Always keep**, **Only once** or undecided), the order (name, category, expiry date or amount left) and one category. A choice you made shows as a chip with ✕ to undo it, and the button counts them. A tap beside the sheet closes it without changing anything. Every list works this way: Stock, Shop, Calendar, Purchases, Statistics and Stock translation. Tap **Select**, tick several items, then choose one action for all of them: **Always keep**, **Only once**, **Thrown away** or a new category.

### Add something without a receipt

Lost the receipt? You can still keep track.

1. In **Stock**, tap **Scan** and photograph the product's barcode, close up and in good light. Already have a photo? Tap **Photo**.
2. Yusri recognises products it has seen. For a new one, type the name once. The same product from another shop often has another barcode: pick your product once, and from then on that barcode finds it too.
3. Check the quantity and category, and add an expiry date if you like. No category fits? Choose **Other** and type a new one, such as Pets. It stays in the list for next time, on receipts too.
4. Tap **Add to stock**.

While you type a name, Yusri lists saved products whose name holds what you typed, or is nearly the same. Tap one to add to it instead of creating a second product. Every box for a product's name works this way: adding by hand, the receipt review, the shopping list, changing a purchase and Ask Yusri's suggestions. Changing a product's own name doesn't, since that would only make two products with one name.

Tap the round **+** beside the search for loose items. If you know the price, type it in. If not, Yusri shows an estimate from the last time you bought it or from similar products. Estimates are always labelled and stay out of your spending totals. With nothing to compare, the price stays unknown.

**What the fields mean:**

| Field | Meaning | Example |
|---|---|---|
| **Sold as** * | How the shop sells it: single pieces, packs (bag, box, bottle), by weight or by volume. The boxes below change to fit | Packs |
| **How many** * | How many pieces or packs you bought, or how much by weight or volume | 1 |
| **In one pack** * and its unit | Only for packs: what's inside one, not how many you bought | 5 pcs for a bag of 5 flatbreads, 1 l for a bottle of milk |
| **Price per …** and **Total price** | Type either one: the other is worked out from how many. Per kg or per l when sold by weight or volume | €1,49 per pack, 2 packs, so €2,98 in total |

On the Stock list each item shows its count with a short unit, such as **1 pk**, **6 pcs** or **1.25 kg**, and a pack shows what's inside under the name, such as *5 pcs each*. A unit typed by hand earlier, such as *Stück* or *pieces*, counts as pieces.

**Coupons:** a coupon isn't listed as a product. Yusri takes it off the items it belongs to, and each item shows its price before and after. A coupon for one product comes off that product. A general coupon is shared across the receipt, except the bottle deposit. Prices are shared out, so an item's price can differ a little from the shop's own sums, but the total stays exact.

**A discount the scan did not find:** tap **% Discount** beside **+ Item** under the lines. Write per cent or an amount and choose all items or some; each item shows its new price, and Yusri says whether the receipt adds up then. **Add** shares the discount by price, exact to the cent. Yusri never adds or suggests one by itself: when the lines and the total differ, it may as well be a reading mistake. Tap the **Discount** row to change or remove it, also later when you correct the saved receipt; it is then one amount. An item with a coupon keeps it and gets no second discount. Bottle deposit and money back are never discounted.

## Ask Yusri

```mermaid
flowchart LR
  A["⌨️ You type a request"] --> B["The AI picks<br/>what you mean"]
  B --> C["Code finds the answer<br/>in your data"]
  C --> D{"A change?"}
  D -- "no" --> E["💬 The answer"]
  D -- "yes" --> F["You tap Confirm"]
  F --> G["💾 Saved"]
```

Type a request in **Ask Yusri** on the **Home** tab and tap **Ask**. On a computer, Enter asks too and Shift+Enter starts a new line; on a phone, Return starts a new line, and only **Ask** sends. The box grows as you type. It takes about 2 seconds, or longer if the AI has to load first.

| Try | You get |
|---|---|
| What expires this week? | A list from your stock |
| What do I have to do this week? | Your events and tasks |
| What do I have today? or What routines and tasks do I have today? | Appointments, tasks, today's routines with their state, and bin collections, together |
| When is the organic bin collected? Which bin goes out this week? Who puts the bins out? | Dates from the saved bin calendar, and the person in charge |
| What can you do? or Make a list of all features | Every feature, one line each, from the help |
| How do I set my PIN? Why is reading a receipt slow? | A short answer from Yusri's own guide, with the guide's paragraphs under it to check |
| Is the server connected? How do I connect another phone? How do I change the AI model? How does Yusri work with no server? How do I move to the iPhone? What will the weather be? | An answer at once, without the AI: the address and since when the server runs, the steps, and for an admin a button to the page. Yusri has no weather |
| When is Selim's next check-up? Which vaccinations are due? | Lines from the Children page, with their dates. The doctor decides |
| What should I buy and when? | The next shopping day and what you'll need |
| Did I miss a task this week? What is most important now? | Tasks past their day and still open; today's plan with everything overdue |
| Which market do I buy from most? When did I last shop? | Your shops ranked by receipts, or your last receipt with the ones before |
| What do the kids have this week? | The children's own appointments and tasks in those days, and their check-ups |
| How are Yusri's answers made? Why an AI without internet? | A short answer from Yusri's guide |
| How much did we spend at Rewe in October? | The total from your receipts |
| Add 2 liters of milk, best before 20 November | A form to check |
| Mia has the dentist on Tuesday at 3 pm | A form to check |
| *and tomorrow?* after *What's on today?* | Tomorrow's plan: a short follow-up reuses the question before |

**The answer stays on Home** until you clear it, so you can follow its steps on other pages and come back. Leave Home while Yusri thinks, and Home shows it still thinking, then the answer. **⌃** folds the answer to one line and **⌄** opens it again; **✕** clears the question and the answer. Asking something new replaces them.

**Nothing changes until you tap Confirm.** Check the form, correct anything, and fill in what's missing, such as a medicine's expiry date. 

**A greeting alone**, such as *Hi!* or *Guten Morgen*, gets Yusri's own short hello with two example questions, the same every time. It never goes to the AI, so children always get the same friendly answer.

**Several things at once:** "we need butter and cheese" gives one form each. Confirm or cancel each one on its own.

**Beyond the fixed answers:** you can also ask for ideas, analysis or how to use the app, such as "What can I cook with what I have?", "How can we spend less?" or "How do I add a receipt?" Ideas come from the AI using a summary of your data, so please check them. If an answer has a number that isn't in your data, Yusri doesn't show it. Anything else, such as "Tell me what's coming up for Selim" or "Who was Napoleon?", is answered by the AI from a summary of everything saved in the app, from every page, and from its own knowledge, with no internet, so it can be wrong. A question about your household is answered only from your data: if it isn't saved, Yusri says so instead of guessing. Explaining questions, such as "What's the difference between the organic and general waste bins?", also go to the AI. A week's plan lists each routine once, with its planned and done days.

Yusri never gives medical advice. **If it may be an emergency**, for example somebody swallowed a cleaner, a battery or too many pills, or is not breathing, Yusri says at once to call the emergency number or a poison centre, without the AI and also while it is off. It knows this by words and can miss one, so never wait for Yusri: call. Ask *Who do I call?* or *What should I do?* right after it, and Yusri says it again, with the advice to stay on the phone. For ten minutes every further question about it, such as *Should I give milk?*, gets the same answer, never a word from the AI. Something for the shopping list or the calendar still opens its form, with the line to call the emergency number above it; only what is clearly about something else comes without. When you tell that somebody is unwell, the AI gives no advice about it either. **Short follow-ups work:** after *What's on today?* ask *and tomorrow?*; after *How much did we spend this month?*, *and last month?*; after *When is the organic bin collected?*, *and the paper bin?*; after *Do we have milk?*, *and butter?*; after *When can I cancel FitPark?*, *and the phone contract?*. Yusri keeps your last question for 10 minutes, only for you on this device, and the answer starts with ↪ and the question it follows on from. **✕** forgets it. **Replying to the AI:** after an answer from the AI, a short reply such as *yes please* or *no thanks* carries on from that answer, so the AI does what it offered. A short message that leans on any answer before it, from the AI or from code, goes to the AI with that answer, list included: *why?*, *tell me more*, *sort them by time*, *only the overdue ones*, *the second one*, *shorter please*, *in German*. Only how it starts counts, so a question that names everything still gets its exact answer. Any other question the AI answers within those 10 minutes may build on the answer before too. A *yes* with nothing before it asks you for a whole question. The AI is told to give the whole answer at once, already sorted, rather than ask whether you want more. A question that names everything stands on its own as before. If the AI is off, every other screen still works.

## Two languages

A home uses two languages. The **main language** comes from the country (Germany: German, France: French; Another country: English) and is the language receipts are read in. You pick the **second language** from the other four (English, German, French, Spanish, Arabic). Yusri translates names from the main language into the second one. If you want one name per product and no translation at all, pick **None (one language)**: there is then no second box, no translating and no Names page. Both choices are fixed the moment the home is created, so stored words never show up under the wrong language. To start over, see [Starting over](#starting-over) below: nothing in the app deletes a home.

Everyone sees product names in their own language, set under **More → Settings → Appearance and language**. One person can see "milk" while another sees "Milch" on the same list. You can type in either language, and Yusri finds the same product.

- New names are translated a few seconds after saving. Until then they show as typed.
- **Names** (More → Products, once called Stock translation): on a phone the names are a list; tap one to open and correct it. On a wide screen they are a table. Filter also has **Not used**: names no product, receipt line or open list item uses, so they can go. **Receipt** shows every way a product was printed on your receipts, never translated. Tap a text to correct a misreading and press Enter: the receipt keeps what was read, the page shows your correction, and the next receipt finds the product by either spelling. A name that is only a receipt's text, such as SULANINEN, counts as used.
- **On the receipt:** the top of each line shows the line as the AI read it from the paper. Yusri recognises the next receipt by it and training data learns from it, so it should match the paper exactly, shortened words included. If it's misread (Sehrkiye for Sehriye), tap the **pencil** and type it as printed; the **ⓘ** explains it. The misreading is remembered as well.
- **Checking a receipt:** the lines stand in a short list with name, category and price. Tap one to open it, and again to close it; what you typed stays. A line with **?** was read with doubt, one with **!** misses something, such as a price. If you save with something missing, Yusri opens that line. An open line has **Product in German** (the receipt's language, whatever language you use) and **Product in English**. Change one and the other follows a moment later; once you type in a box yourself, the other no longer changes it. Both stay editable because translations can be wrong, and **Save** keeps both as you left them. While a name is being translated the line says so, and **Try again** stands there if it could not be. A line removed by mistake comes back with **Undo** in the message at the bottom. The printed line stays above each name. Reading a receipt no longer waits for translations.
- **To see both spellings,** tap a stock item, or open **More > Products > Names** and search.
- **Check names:** under **Filter** on the Names tab, **All** and **Same** filter the list, each with its count. **Same** shows names written alike in both languages, such as "Fool | Fool"; they come first. Each name has a translate button after its note. It translates what is in the boxes now, even unsaved typing: first a nearly identical saved name, such as "Zwiebeln" for "Zwieblen", at once, else the AI, in about a second. **✓** takes it, and a misspelt duplicate merges with the right name. **✕** turns it down. Nothing is stored: every tap translates afresh, and a second tap asks for another wording that avoids the ones you turned down. If the name fits already, it says **Fits as it is**. Saving a name keeps your search and your place on the page. The bin removes only the translation.
- **Your own categories are in that list too,** marked as your own. These are the words your receipts brought in, such as "Blumen" or "School", which used to read the same in both languages. Correct or translate them like a name. A category keeps the word it was saved under, because every product and receipt line points at it, so only what you read of it changes and there is no bin on its row. The six built-in categories (Food, Drinks, Household, Medicine, Hygiene, Other) are translated by Yusri itself; they are on the list too, marked as Yusri's own, with boxes only to read and no translate button, so every category you can meet is there whichever way it came in. An older receipt line keeps the word it was saved under, so Statistics can still show it.
- Translations can be wrong, especially on long or technical receipt lines. Correct them in either place. Yusri keeps your version.

**Write both names and Yusri won't translate.** When you add or change a product, fill in the name in both languages, and they're kept exactly as written. This is best for brand names.

Under **More > Products > Names**, tap ✕ to remove an entry. If a product still uses the name, Yusri translates it again, and entries nothing uses are marked.

Event and task titles aren't translated.

### Starting over

Nothing in the app deletes a home, so no tap can do it by mistake. To start over, do it on the computer where Yusri runs: stop Yusri, move the data folder aside, and start Yusri again. It makes a new, empty home, and your old data stays in the moved folder (move it back to use it again). Nothing is deleted. Run these in Yusri's own folder; the folder is `data` unless you set `HOUSEHOLD_DATA`.

With the start script (stop it first with Ctrl+C):

```bash
mv data data-old
./start.sh
```

With Docker (on Linux put `sudo` in front of `docker`):

```bash
docker compose down
mv data data-old
mkdir -p data
docker compose up -d
```

An admin sees where the data folder is under **More → Settings → About Yusri**.

## Reminders

Any product with an expiry date gets a reminder while some is left. Reminders appear on the **Home** tab under **Needs attention**, with a number on the tab. Each has one button: **Used**, or **Thrown away** once it has expired. The three dots beside it hold the rest: the other of the two, **Later** (3 days) and **Dismiss**.

Medicines are ordinary products: choose the category **Medicine** on any receipt, and the expiry date becomes required. When one has expired, Yusri tells you to dispose of it safely. Yusri never gives medical advice.

Change how early you're warned under **More → Settings → Notifications**. Reminders appear in the app. For a message on the phone while Yusri is closed there are two ways: the phone's own calendar ([Calendar on the phones](#calendar-on-the-phones)), or notifications over HTTPS ([Connected features](#connected-features)).

## Shopping

```mermaid
flowchart LR
  A["📦 Stock and how fast<br/>you use it"] --> B["Fill my list"]
  C["🗓️ Your shopping days"] --> B
  B --> D["🛒 One list,<br/>each item with its reason"]
  D --> E["✔️ Tick items<br/>at the shop"]
  E --> F["Scan the receipt<br/>adds the stock"]
  F --> A
```

The **Shop** tab keeps one list for the whole family. It refreshes by itself, so two people can shop from it at once.

**By market.** Each item shows a market: where you buy it most, counted from your receipts, or the one you chose. Change it with the small menu on the item (**Other…** adds a new name); Yusri remembers it for that product. The list is grouped by market, and **Filter** beside the search shows one market at a time: choose **Lidl** to see only what to buy there, plus anything with no market yet, and finish there before going to the next shop. **All** shows everything again.

**Opening quickly** (with HTTPS): the phone keeps Yusri's own files and opens from them, so away from home it waits only for your data. A new version of Yusri is fetched in the background, a few files at a time and after the page you are waiting for, and used the next time you open it. Pictures come when they are shown for the first time. **More → Settings → About Yusri** shows the version this device runs; when the computer has a newer one, it says so and **Update now** loads it at once. On an iPhone the home-screen icon keeps its own copy, apart from Safari.

**On a slow connection**, such as a VPN: a page you have opened before shows what it knows after a moment and is drawn again when something newer arrives. One lost request is asked for again by itself; Yusri says that it can't be reached only after asking twice more. What you save is never sent a second time by itself.

**In the shop with no connection** (needs [HTTPS](#https-optional)): the phone keeps the last list. Open Yusri as usual, even with no Wi-Fi or mobile data reaching home; the list says when it's from. With mobile data on, the home address doesn't answer, so Yusri asks twice, which takes about 6 seconds, says **Looking for Yusri at home** and asks about 3 seconds more, then shows the kept list. This second look is for opening from the home screen at home, when the phone's Wi-Fi is still waking up: if home answers within the next minute while you are still on that list, Home opens by itself. Away from home, ticks wait on the phone at once and move down the list as usual. Away from home only the shopping list works: the other tabs are greyed out until the phone reaches Yusri again, and it checks by itself every few seconds. The kept list lives in this device's browser storage for Yusri, and nowhere else; it needs HTTPS because phones only allow a web page to keep files for offline use over a secure address. Ticks wait on the phone and are sent once it reaches Yusri again, each one once, even if it's sent twice. Over HTTPS the barcode button also reads barcodes live from the camera.

**Passing a market?** Tap **Fill my list**. Yusri adds what you'll need until your next shopping day, right away. Each item shows why, such as "Runs out 07/11". It needs no chat and works even if the AI is off.

To add anything else, tap the **+** beside the search box. As you type, saved products are offered: tap one so it joins that product instead of becoming a new one. The search box finds a line on a long list. Tap **−** or **+** to change how many. The circle ticks; a tap on the name opens the product's own page, where you change its name, details or **Add to the list when down to**. You come back to the list where you were. For something typed in that isn't a product yet, a tap on the name changes its name, quantity, unit or note. To remove it, tap its three dots, then **Remove**. If it's an Always keep item that's still low, it comes back the next time you tap **Make my shopping list now**. To stop it for good, tap its name and choose **Only once**.

**You decide what comes back.** Each product is one of two kinds:

| Choice | Example | What happens |
|---|---|---|
| **Always keep** | Bread, milk | Goes on the list when it runs low |
| **Only once** | A hose, sandpaper | Never comes back |

When something you haven't decided on is used up, the Shop tab asks **Will you need these again?** once. To decide sooner, or to change your mind, tap a stock item. For Always keep, set **Add to the list when down to**. It starts at 1. Tap **Only once** on a suggestion to stop it for good. Medicines and bottle deposit are never listed.

**Taking the list with you.** Yusri only opens on your home Wi-Fi, so before you leave, tap **Copy list** on the Shop tab. It opens the phone's share window where the browser has one, and else copies a list titled with today's date, with one line for each item and its count.

- **iPhone, when it was copied:** open Notes, make a new note and paste. To tick items off, select the lines and tap the Checklist button.
- **Android:** the share menu opens, so pick Keep or another notes app. If it doesn't open, paste the copied text yourself. In Keep, turn on tick boxes from the note's menu.

It's a copy, so ticks in your notes don't reach Yusri. Scanning the receipt at home clears the items as usual.

**At the shop**, tick items as you go. Ticking doesn't change your stock. Back home, scan the receipt: this adds the stock and clears those items from the list. No receipt? Tap **No receipt? Add ticked items to stock**.

**Shop less often:** tick your shopping days under **More → Settings → Shopping days**, one or several. The list covers everything until the next of them. The **Reserve** adds enough for a little longer, in case you can't go on the day: 1.5 days unless you change it. The page says in one sentence what your choice means. If something will run out sooner, Yusri tells you.

**How much to keep** on the same page chooses how the list plans: **A fixed reserve** (the pace of the last four weeks and the same extra days for everything, as before), or **How sure it lasts**: enough for each product to last until the next shopping day 9 times in 10, from its own habits over four months. Steady products then get little extra and irregular ones more, and each line says why, for example "About 3 a week, 90% sure it lasts until Wed 18 Nov". A product with too little history is planned the plain way.

> **Tap − as you use things.** That keeps stock right, so Always keep items are listed on time. With at least 3 uses over a week, Yusri also lists them earlier if they won't last until your next shopping day.

## Calendar and tasks

**Schedule-first Home and Appearance:** In More → Settings → Appearance and language, choose one of seven color palettes: Burgundy, Terracotta, Olive, Forest, Honey, Rose or Graphite. Each palette previews both light and dark colors and tints the Family tree paper. The tree artwork itself stays the same. Light/dark can follow the device; Rosewood or White changes the light canvas only (Dark uses the palette’s dark canvas). Reduced motion follows the operating system. Choose from eleven font families; the selection applies throughout pages, dialogs and popups. Adjust text in 5% steps from 90% to 125%, or reset to 100%; cards and icons keep their dimensions. Appearance also contains Family board colors: these identify people’s calendar entries and task highlights, separate from the page palette. Your personal color/icon appears on the account selection screen. Older saved Plain preferences move to Family while keeping your palette and other appearance choices. **Theme** shows large picture tiles, the chosen one with a check mark, and switches on a look in one tap: **Snow** (a bright snowy day, by night a dark one, with flakes falling behind the cards), **Lanterns** (dark teal board, lanterns that glow for a moment when you open Yusri, and a crescent), or one of five more: **Explorers**, **Playground**, **Spring garden**, **Sticker club** and **Winter woods**. Each brings its own colours, pictures and routine pictures (where it has none for a routine, the usual picture shows; pictures you uploaded never change). The sign-in page shows the theme of the last person who signed in on that device, without pictures. The sign-in page keeps just the theme's plain colour. Every theme has a light and a dark version and follows Light, Dark or the device, as you chose. Its colours, background and decoration are fixed while it is on (those choices are greyed out); light or dark, font, text size and motion still work. **Standard** brings back exactly what you had. A theme changes only the look, never what a button does.

**Your settings follow you:** appearance, Home cards and their order, the Routines card columns, the page bar, the Stock sort and the shopping-list market are saved with your profile, so every phone or computer you sign in on looks the same. Who is signed in, the photo screensaver, the sidebar and drafts stay on each device.

With a new style, Home shows **Next up** first: the next timed appointment the signed-in person may see, using the household time zone. It updates each minute while Home is open. All-day events do not receive an invented time. If there is no timed appointment or the calendar cannot be loaded, the page says so. Today's agenda follows, then summaries, Ask Yusri and Scan. The **Receipt** card holds **Capture** and **Upload** side by side; the pencil moves or hides it as one card. **Little wins** shows each child's stars and how close the next reward is, only for people with a routine that earns stars; a child sees only their own.

The Calendar is the place to manage both events and tasks; there is no separate Tasks page. Its Week view uses seven day columns with each entry's time under its title. Day shows one column per account. Tasks can have an optional time; timed items appear first in time order, followed by untimed items. Month shows a calendar grid. The equal-sized Everyone/person filters sit in one row; other filters stay under **Filter**. Previous and next move through the selected period; tap the date to go straight to any day. **Today** comes up once today is out of sight (on a wide screen it stays in its place, greyed out). While you search, the results come first and the rest steps aside. Tap an appointment for its details, with **Edit** and **Remove** below; removal asks first. Save prevents duplicate submissions and keeps the form if the server rejects it.

**In the earlier appearance**, Home opens with a greeting and up to three cards for today: your **tasks** (and how many are late), the **bins** going out tonight or next, and how much is **running out**, with how many things are on the list, and **what stands out** when Statistics finds something new. Tap a card to open its page. The pencil beside the greeting chooses which of these cards this device shows. Each area of the app has its own colour on its top bar, its tab and its round icons (Shop raspberry, Stock orange, Calendar red, Routines purple, Children blue, Bins yellow); buttons keep the colour you chose under **Language, colours, currency**.

A new home shows its **First steps** on Home (add your family, a first date, the bin calendar) to an admin, until there is something to see or you close the card. The **Home** tab shows what's on **today** and **tomorrow**, and anything overdue: yours, the whole family's, and the children's. Everything for a child, whether tasks, appointments, routines or the Children page, is the same for both parents. Home, the Calendar, Routines and Children refresh by themselves, so a change on one phone shows on the other within about 10 seconds. A screen doesn't refresh while you type in it or a form is open. The **Calendar** tab shows your **Day**, **Week** or **Month**, for everyone or one person. Each person has a colour, and tapping a day in the month opens it.

Tap **+** and choose at the top of the form; what you typed stays when you switch.

| At the top | Needs | Good for |
|---|---|---|
| **Event** | A title and date | Appointments, school trips, birthdays |
| **Task** | A title | Jobs for someone, with or without a date |

For an event, the end follows the start by an hour until you set it yourself, and **Until** appears once it repeats. A box without a time says **No time**; tap it to choose one on the clock. Set an optional time on a task to place it in the calendar day; tasks without a time appear after timed entries. In Day, each account has its own column; Week uses seven day columns, with each entry's time below its title. Tap the round tick on a task when it's done. Leave **For whom** on **Everyone** for family plans. Both can repeat every day, week, month or year. When a repeating task is done, it moves to its next date, also when you tick it before its day. A repeating task needs a due date to count from. Its later dates show too, with a dashed repeat sign instead of the tick: you tick it once that date is due. A ticked task stays on its day, faded, with who ticked it; ticked by mistake? Tap its tick once more, or **Undo** on the note that appears at the bottom right after. **Remove**, behind the three dots beside it, deletes it for good. **Phone alert** on the form chooses when the phone's calendar rings for that entry (see below). Editing a repeating event changes every date in the series.

**Month** shows the grid first, with the weekday names on top, then overdue tasks. The week starts on Monday unless an admin chooses another day under **More → Settings → Country and currency → Week starts on**; it applies to Week too, for everyone.

**Search:** type a word or two in the box with the magnifier, under **Day / Week / Month**, to find an entry by its title, person, place or note, from any date, not only the days on screen. Tasks ticked done are found too, under **Earlier**, faded, with the day and who ticked them. Every word must match, and capitals don't matter. A family member's name also finds what is for the whole family, because it is for them too. Results come in **Coming up** (soonest first), **No date yet** and **Earlier** (latest first), each with its date. A repeating event shows its next date. Tap one to open it; clear the box (x) to see the calendar again. **For whom** and **Order by** sit as two small menus under the search box and stay there while you search; with a person chosen, search looks only through what that person sees.

**Booking an appointment:** Yusri can't phone anyone, so make a task such as "Book dentist for Mia", with no date. Once you've booked, tap **Booked** on the task and add the date. It becomes an appointment on the calendar for the same person.

**Priority:** give an event or task a High, Normal or Low priority on its form. High shows a flag. Under **Order by** on Home, or under **Filter** in the Calendar, choose Date, Priority or Person. The Calendar's **Filter** also shows one person's entries. This sorts overdue tasks, each day and tasks with no date, and the **Home** tab follows the same choice on that device. Only tasks can be overdue, because events have no Done button.

Add family members under **More → Settings → People**. Download your calendar as a file under **More → Settings → Data and backup**; **Import a calendar file** there opens **Import a plan** below.

### Calendar on the phones

Each person can have Yusri's calendar inside their phone's own calendar app, with the phone's own alerts. Under **Calendar → Yusri's calendar on my phone**, tap **Show calendar links**, choose what goes in, and **Make a link**. Everyone makes their own, children too; an admin can make one for anyone and sees every link, everyone else only their own.

- The link holds what that person sees in Yusri: their own entries, the whole family's and, for a grown-up, the children's. Open tasks with a date come as **To do:** entries. Bin collection days and entries from imported plans can be left out.
- Alerts ring in the phone's calendar app, never from Yusri itself. An entry's own **Phone alert** counts first: when it starts, 15 minutes, 1 hour or 1 day before for an event with a time; that morning at 08:00, the evening before at 18:00, or two days before for a whole day or a task. **Own time** picks the day (up to 7 days before) and the clock time. **No alert** leaves it silent. **Standard** follows the link's **Alerts** setting: an hour before an entry with a time, and at 18:00 the evening before a whole day.
- A child's link holds only what a parent lets them see: no entries when their Calendar is hidden, no bin days when Bins is hidden. A child makes their own link under **Calendar → Yusri's calendar on my phone**.
- It's one way: entries made on the phone don't come back to Yusri. The phone reads the link about once an hour while it's on the home Wi-Fi, and keeps what it last read when it's away.
- **The link and its QR code are shown only once**, right after you tap **Make**. Yusri keeps no copy of the link,
  only a fingerprint of it, so a backup of your data carries no working calendar link. Add it to the phone while it
  is on the screen; afterwards the list only says *Shown once, when it was made*.
- **New link** gives a person a fresh one — for a second phone, or a link nobody has any more. The old one stops
  working at that moment, so the phone that used it needs the new one.
- **Take back** ends a link: the phone gets no more updates.

| Phone | How to add the link |
|---|---|
| iPhone and iPad | Copy the link, then **Settings → Calendar** (on newer iPhones **Settings → Apps → Calendar**) **→ Calendar Accounts → Add Account → Other → Add Subscribed Calendar**, and paste it. If its alerts don't ring, turn off **Remove Alerts** there |
| Android | Install the free **ICSx⁵** app, add a subscription with the link or by scanning the QR code |
| Every entry | Has an **Open in Yusri** link: it opens that day in Yusri, and a task there to tick off with one tap. Ticking off an alert on the phone doesn't change Yusri |
| Not Google Calendar's "From URL" | Google fetches the link from its own servers on the internet. They can't reach your home, and it would send the family's calendar out of it |

### Import a plan

```mermaid
flowchart LR
  A["📄 CSV, calendar file,<br/>PDF or photo"] --> B["Yusri reads it<br/>page by page"]
  B --> C["Code checks each date<br/>against the file"]
  C --> D["✏️ You choose<br/>what each row becomes"]
  D --> E["💾 Save"]
  E --> F["🗓️ Calendar, tasks,<br/>routines"]
```

A club's season plan, the KITA's year or a phone calendar export can become calendar entries. Tap **Import** on the Calendar tab, or **Import a plan** on a child's page.

1. Give the plan a name, such as *Football club*, choose for whom (one or more people, such as both parents; none chosen is everyone), and choose the file: a CSV or TSV table with a date column, an `.ics` calendar file, or a `.zip` of them, several at once; or one PDF or photo.
2. Every row is shown with the line it came from. For each, choose **Event**, **Task**, **Reminder**, **Routine**, **Event and reminder** or **Skip**, and for whom. Yusri presets the choice from what the row looks like:

| Row | Preset |
|---|---|
| Closed days, holidays | Event and reminder: the event, and a reminder 14 days before to arrange care |
| Things to bring | A reminder the evening before |
| Deadlines, sign-ups | A task due that day |
| Every week | A routine |
| Anything else | An event |

3. **Choose for all of a kind** changes every row of one kind at once, and for a reminder sets how many **Days before**. Each row shows who it's for: tap the pencil to choose other people for that date only. A routine is for one person or everyone, so pick one for a routine row, or make it an event. Next time the same plan opens with these choices and people. A row without a readable date is marked and skipped until you give it one.
4. Nothing is saved until you tap **Save**, and then everything is saved together.

Import the same plan again under its name and Yusri remembers its person and your choices, and marks each row **New**, **Changed** or **Already saved**. Rows the file no longer has are listed, and ticked ones are removed with their reminders. In the Calendar, **From a plan** shows only what one plan brought. Nothing is fetched: you bring the file.

**From a PDF or a photo.** Choose the KITA's year as a PDF, a school's holiday list, a club plan or a photo of a letter, on its own. Yusri reads it a page at a time and shows **Reading page 2 of 4**.

- A PDF with text: code finds every date, range and time itself (`23.12.–02.01.`, `Mo 14.10.`, `14.–18.10.`, `14. Oktober`, `KW 42`, English and German months). A date without a year gets it from the plan: a printed year wins, and a school or KITA year such as `2026/27` runs August to July. The AI then writes the rows from each page with those dates.
- Every row is checked by code. A date the AI gave that isn't in the file is marked **Date not found in the file** and set to Skip. A weekday printed beside a date that doesn't match it is marked **Weekday doesn't match**. A date code found that the AI left out comes as its own row, **Only found by code**, also set to Skip. For something over several days, such as a holiday week, the end date is taken from the file even when the AI reads only the first day: the row is marked **End date from the file** and is not set to Skip, because the date now comes from your paper.
- Without the AI (switched off, or the AI server away), a PDF with text still gives one row per date, with its line as the title: correct the titles before saving.
- A scanned PDF or a photo needs the AI. Its rows are marked **From a photo: check it**: compare every date with the paper.

The file is read in memory and never kept.

**From a phone calendar.** Bring the calendar as a file; **From a phone calendar** on the Import page shows the steps too.

| Calendar | How to get the file |
|---|---|
| Google Calendar, and most Android phones | On a computer, open calendar.google.com, then **Settings → Import and export → Export**. It saves a `.zip` with one file per calendar: choose the `.zip` as it is |
| iPhone and iPad | The phone can't save a calendar file itself. On a Mac with the same iCloud account, open Calendar, choose the calendar, then **File → Export → Export** |
| Outlook on Windows | Open the calendar, then **File → Save Calendar** |

What Yusri does with it:

- Entries that ended more than a month ago are left out, and the page says how many. Tick **Include the past year** before choosing the file to bring the last year too. Past entries are never offered for removal on a later import.
- With several calendars, such as Google's `.zip`, **Calendars in the file** lists each with its number of entries, and sets **For whom** and **Save as** for all of one calendar at once.
- Times written in another time zone come in your own time. An all-day entry over several days shows on each of its days.
- Repeats come along: every day, week, month or year stays one repeating entry, and "every Monday and Wednesday" becomes one weekly entry for each day. A repeat Yusri can't keep exactly, such as every second week, the second Tuesday, or a series with dates left out or moved, comes as its single dates from a month ago to a year ahead, each marked **One date of a repeat**. A rule Yusri doesn't know at all keeps its first date and is marked **Only the first date**.
- Cancelled entries and alarms are left out. An entry that is in two files comes once.
- Only a daily or weekly repeat is preset to Routine. A birthday every year stays an event.

## Routines

Track what you do regularly, such as the gym. Open **More → Routines**, tap **+** and choose **A routine of your own**.

| Choose | Example |
|---|---|
| Name and days | Gym, on Monday, Thursday and Friday; **All days** picks the whole week at once |
| Weeks | Every week, every second week, or chosen weeks of the month |
| Several times a day, if you want | Tap **Add a time** for each one, with its own name and clock time |
| Time and duration, if you want | 18:00, 60 minutes |
| Start and end dates, if you want | From 2 November |

**Stars for children:** one of Yusri's routines starts with 1 star per tick, a routine you make yourself with none. Change **Stars per tick** in the routine; 0 means none. A new star rate counts for ticks not yet done; ticks already done keep their stars. Taking a tick back takes its stars back, and stars count from the day they came in Yusri, not for earlier ticks. Each child's **star card** sits under **Stars and rewards** at the bottom of **Routines**, and on **Home**, with a bar to the next reward. Tap it to open the child's **Rewards**: add one (*Cinema, 20 stars*), tap **Given** once the child got it (its stars come off), or tap **Edit** under the rewards table to change names, stars or **Celebration**, then **Save** once; **✕** on a row removes that reward (rewards already given keep their name and stars in the history); the **History** shows what earned and what spent stars. Each reward has a **Celebration** (stars, fireworks, balloons, confetti, hearts, snow, bubbles, petals or sparkles): when a tick earns stars, each tick plays the celebration of the biggest reward the child's stars have just come to again, counted in steps of that reward. With rewards at 1, 2 and 5 stars, the ticks play 1, 2, 1, 2, 5, 2 and so on: 4 stars are two steps of 2, and the fifth star is the first time 5 is reached. A tick that reaches no reward shows the plain stars. If the phone is set to reduce motion, no celebration plays. A child sees only their own stars and can't change rewards. The Home card can be hidden under **Cards on Home**. Only grown-ups set stars and rewards. Each completed tick keeps its original child, routine name and stars when a routine changes. Undo removes that original award, and restoring the tick restores it. If a tick is undone after a reward was given, the card shows 0 and new stars first make up the difference before another reward can be given.

**Yusri's routines:** on the Routines page, every activity suggestion is available for every child, with no age filtering. Adults can also choose general household activities for any account. Open a person’s card to view and edit their assigned routines and, for children, their rewards. Choose a Green, Pink or Blue routine illustration set with the small circular icons beside the routine actions; the choice is independent of gender, account icon and calendar color. Cleaning, shown with a cleaning brush, Shower and Wake up (an alarm clock) are available as Yusri's routines for every account. Home has one **Routines** card with scrollable columns for selected people with activities due today. Other routines show by default. Tap the sun icon beside the account icons to add Yusri's routines; tap it again to hide them. There is no dropdown. The first account icon stays visible when the card is narrow. Tap a tile to mark it done; it highlights and shows Done without a checkbox. The card scrolls sideways when needed. Its top-right button opens a viewport-sized view; each person’s list scrolls vertically within its own column.

**Tick it off:** on **Home**, tap a routine tile to mark it done or undo it; the tile highlights without a checkbox. The **Routines** page opens on today and shows a checkbox for each time: use the arrows to pick another date and see what's planned and its status. Future dates can be seen but not ticked. In a routine's month view you can tap a day to tick it, or to open it if it has several times. You can also tick an unplanned day, which counts as extra, or untick a mistake.

**Find and order routines:** on the Routines page, select one person, choose **Yusri's routines** or **Other routines**, or search by name. Open **Manage routines by person** to edit a specific account; custom and other routines always remain visible, and one **Yusri's routines** button adds or hides the preset activities. Search stays above the equal-width Select, Edit and Yusri's buttons. Tap a routine card to edit it; drag it by its six dots to another place, or use the moves behind its three dots. Home's Routines card shows each person's routines in this order. The order is saved for the whole family, so it's the same on every phone and computer. Add one with **+**, then **A routine of your own**; its form offers your own picture below the name for a routine you make yourself (a PNG up to 10 MB, scaled down to fit 312 × 312 px if it's bigger; Yusri's routines keep theirs). The picture is saved with the family's data and moves with every backup. **Family routines**, also behind the **+**, keep a routine once with its name, stars and picture: pick it from the list (search on top) and add it to anyone. The picture is stored one time, not once per person; ✕ takes it off the list and everyone who has it keeps it. The pencil (grown-ups only) changes its name, stars or picture for everyone who has it, in one go: their days, times and order stay, and nobody has to add it again. Someone who renamed their own copy or gave it other stars keeps their choice; stars already earned stay. The page opens with the day you are on, then the progress by month. At its bottom, Manage routines by person and Stars and rewards fold open with their arrow and stay as you left them when you switch pages. On the main Routines list, drag a planned entry by its six dots, or use its three dots, to set that date’s order; it's the same on every device. On Home, select one or more person icons. Other routines show by default; tap the sun icon to add Yusri's routines, and tap it again to hide them; the full-screen button stays at the right of the card heading. The columns share the card's width evenly; when they don't fit, they shrink evenly but never below their longest word or picture, and only then does the card scroll sideways. **Overdue** on Home has the same person icons, only for people with something overdue.

**See your progress:** each routine shows done out of planned, the percentage, extra days, time spent and planned days in a row. With several times a day, each one counts, a day with only some done shows half filled, and a day counts towards planned days in a row only when all are done. **More → Statistics** shows them too.

**Ask Yusri** can answer too, such as "How was my gym progress last week?" Use the name you gave the routine. Ask "What do I have set for every day?" and Yusri lists every routine set for all days, with its time.

**Keep your routines safe:** under **More → Settings → Data and backup**, Yusri keeps a routines file with every routine and tick, updated after each change. **Download routines file** gives you a copy, and **Download routines (CSV)** is for a spreadsheet. The file on this computer is lost with the computer, so keep a copy somewhere else, such as your phone or a USB stick. **Restore a routines file** adds it back and never deletes anything.

## Children

```mermaid
flowchart LR
  A["👶 Add a child<br/>with the birth date"] --> B["Check-ups, dentist,<br/>vaccinations listed"]
  B --> C["🔔 A task to book each<br/>before its time starts"]
  C --> D["Booked"]
  D --> E["🗓️ The appointment<br/>in the calendar"]
  E --> F["✔️ Done, with the date"]
```

Keep each child's check-ups, dentist checks, vaccinations and own activities in one place, with a reminder to book each one. Open **More → Children** and tap **Add a child**. Type the child's name and give the birth date. **Fill in from a booklet photo** does that for you from the Kinderheft label, the Teilnahmekarte or the Impfpass cover, and offers the page's dates once the child is saved. Tick the lists you want: **Check-ups (U)**, **Dentist** and **Vaccinations**.

**You check the dates.** Before saving, tick **I'll check all dates myself** (the ⓘ beside it says why). Yusri counts the dates from your country's usual schedule, where it has one, or reads them from a photo, and they can be wrong or missing. You, the parents, are responsible: compare them with your child's own health and vaccination records (in Germany the Kinderheft, the dentist's Kinderpass and the Impfpass) and what your doctor says, and change or add dates on the child's page. A child you removed and add again by the same name comes back with their lines.

**Deleting a child completely.** Behind the three dots at the top of the child's page an admin finds **Delete child completely**; the birth date, the lists and removing the child's list are there too. It first lists what goes for good: the profile (name, birth date, PIN, colour, icon), all check-up, dentist and vaccination lines with their done dates, tasks, appointments and routines for this child alone, what the child asked Yusri, and their sign-ins, notifications and calendar link. Entries shared with others stay and only lose the child; receipts, stock and list entries the child made stay without the name, so your numbers stay right. Backup files made before still hold the child until newer ones replace them. Type the child's name to confirm. **Remove this child's list** below it only removes the lists and keeps the person.

Where Yusri knows your country's schedule, it fills it in, counted from the birth date. Every line can be changed or removed, because your doctor decides. **Germany is the only country with a ready-made schedule so far.** Anywhere else nothing is filled in: a child's lists start empty, because one country's dates would be wrong for another. You then add your own lines, or scan a booklet page and confirm what Yusri found. A child keeps the country their lines came from, so if you move abroad their booklet still reads as it did. Your country is set under **More → Settings → Country and currency**.

Germany's schedule, counted from the birth date:

| List | Lines |
|---|---|
| Check-ups (U) | U1 to U9 and J1 from the Kinder-Untersuchungsheft, plus U10, U11 and J2, which not every insurer pays |
| Dentist | FU1a (6 to 9 months), FU1b, FU1c, three FU2 checks up to age 6, then a check every 6 months. Booklets that call them UZ1 to UZ6 or Z1 to Z6 are read as the same |
| Vaccinations | One line per dose, as in the booklet's own table: 6-in-1, pneumococcus and meningococcus B at 2, 4 and 11 to 12 months, rotavirus, measles-mumps-rubella and chickenpox twice, meningococcus C, the boosters and HPV. Doses due at the same visit share one reminder |
| Own activities | Anything else, such as a swimming course or school enrolment, by date or by age |

Each line shows when it's due, its state (**Time to book**, **Due now**, **Done**, **Missed** or a date to come) and its reminder.

**Reminders:** each line gets a task, such as "Book U7 for Mia at the paediatrician", some days before its time starts. It's 90 days, about 3 months, unless you change **Remind days before** on the Children page. Each line can have its own number: tap the line. The task shows on everyone's **Home**, not only the child's, and in the **Calendar**, and **Booked** turns it into the appointment.

**Done:** tap ✓ and pick the date. A repeating line, like the dentist every 6 months, starts again from that date with a new reminder. **Not done** in the same window takes a tick back. To fix a saved date, tap the line and change **Done on** (**Last done on** for a repeating line), or empty it if it wasn't done; correcting it doesn't count another time.

**Remove a line:** tap the three dots on it, then **Remove**, and confirm. Its reminder goes too. After changing or removing a line, the list stays where you were.

**Bring a line back:** removed lines are folded away under **Removed lines** at the bottom of the child's page. **Bring back** puts one back in its list, with its done date, and its reminder if it's still to book. The bin next to it deletes a line for good, with its done dates, after you confirm, for example a test entry; this can't be undone. You don't need to remove a check-up that was already done: tick it with its date instead, or scan the booklet.

**Not planned:** a line you won't do, such as a vaccination the doctor advised against or one given abroad, doesn't need removing. Tap its three dots, then **Not planned**, with a reason if you like. It stays in its list, greyed out, with no reminder, and isn't counted as missed. **Plan again** on the line undoes it. A date saved for it later, by hand or from a scan, marks it done.

**Scanning a booklet is optional.** Yusri already lists the usual check-ups, dentist checks and vaccinations from the birth date, each with a reminder to book it. A scan only saves typing for dates already written down, such as check-ups and vaccinations done before you started with Yusri. Nothing is added or deleted by itself: a vaccination read from the Impfpass is matched to the listed dose it belongs to (the first open one of its series), and when you save, that dose is marked done on the date in the pass and its booking reminder goes away. A vaccination with no matching line can be added as a new line or skipped, and doses not in the pass stay open with their reminders. The ⓘ beside the button says the same.

**Scan a page:** tap **Scan booklet** and photograph one page of your child's health or vaccination record (in Germany the Kinderheft, the dentist's Kinderpass or the Impfpass). Outside Germany Yusri doesn't know the booklet's layout, so it copies each dated line exactly as printed, in its own language, and you say which line each one is or add it as a new line. Reading takes about half a minute, an Impfpass page about a minute. You can switch to another page or app meanwhile: Yusri keeps reading, the child's line under Children shows *Reading the booklet page…*, and the read page opens when you come back to the child. Yusri reads:

- the name and birth date, and warns you if they belong to another child;
- the doctor's planned dates printed on the Kinderheft label, which replace the counted ones;
- the dates written in the Teilnahmekarte's Termin boxes;
- each Impfpass line's date and vaccine stickers. Code knows which diseases each vaccine covers, such as Hexyon for the 6-in-1 or Priorix-Tetra for measles-mumps-rubella and chickenpox, and gives each date to the next open dose. An Impfpass page is read twice, the second time only its left-hand page, which finds more stickers, so it takes about a minute. A sticker on the right-hand page, such as Rotarix, can still be missed: add it in the row's **Belongs to**.

You check every row, untick or change it, and tap **Save the dates**. A date before the birth date or in the future is marked and left unticked, such as a year written wrong. So is an Impfpass line the two reads gave different dates (both are shown), or a sticker read in two lines. Nothing is saved before that, and the photo isn't kept. A date already saved isn't offered again, so reading the same page twice is safe. A date for a line you removed, or from a list you didn't choose, offers **Bring back:** with that line's name, such as *Bring back: U5 check-up*, already chosen: saving puts the line back in its own list, marked done.

A child added later in life shows past lines as **Missed** until you tick them or scan the booklet.

## Bin collection

Yusri reads your waste company's calendar once a year and reminds you the evening before each collection, only for the bins you choose.

**Set it up:** open **More → Bins** and tap **Bins and reminders** (the settings button beside the **+**, once there are dates).

| Setting | What it does |
|---|---|
| **Waste company** | **ALBA** uses ALBA's colours: grey Restmüll, yellow Gelbe Tonne, green Biotonne, blue Papier. **Other company** starts with common colours to change |
| **Who puts the bins out** | One or more people, or **Everyone**. They get the reminder, and only their calendar links on the phones get the bin days |
| **Phone alert** | When phones ring for every bin day at once: **Standard** (the evening before), that morning, two days before, an **Own time**, or **No alert**. It rings in the phone's calendar app only |
| **Bins** | Tick the bins you want a reminder for. Each has a name and a colour. The colour must match the bin picture in your company's calendar, because Yusri gives each picture to the nearest colour. Add a bin, such as Glas, or remove one |

**Read the calendar:** tap **+**, then **Read a calendar (PDF or photo)**. While there are no dates yet, the button stands on the page itself.

- **The company's PDF**, such as ALBA's Entsorgungskalender, is read by code, not the AI: every bin picture on its day, exactly, in about a second.
- **A photo** is read by the AI. It works best with one month per photo. A whole year in one photo is often misread.

You see every collection found, by month, with its date and bin. Untick a wrong row, or change its date or bin. A picture in a colour Yusri doesn't know is left unticked: choose its bin. Bins without a reminder are saved too, marked **no reminder**, so switching one on later needs no new reading. Only ticked rows are saved, when you tap **Save the collections**. The file isn't kept.

**Double-check with the AI:** for a PDF, this button lets the AI look over each month, which takes about 2 minutes. Code stays in charge: a row the AI didn't see is marked but stays ticked, and a day only the AI saw is added unticked for you to check in the calendar.

**Next year:** read the new calendar with **Replace coming collections in the same months** ticked, and it takes over the coming days.

**Reminders:** each collection day with a chosen bin gets one task the day before, such as "Gelbe Tonne und Biotonne raus (Abholung Do 3.12.)". It shows on **Home** and in the **Calendar**. Ticking it marks it done. Choosing other bins or another person updates the coming reminders, and a reminder you ticked stays done.

**Change it later:** on the **Bins** page, a tap on a collection changes its date or bin; the three dots beside it hold **Remove**, which also takes its reminder. **+**, then **Add a collection** adds one by hand, such as a bulky-waste pickup.

## Contracts

Open **More → Contracts** (you can also put it on the bar under **More → Settings → Menu bar**). At the top you see what your running contracts cost **per month** and **per year**.

- **+** adds something: **Type in** takes a contract (gym, internet, mobile, streaming, energy, insurance, health fund), a paper (ID card, passport, driving licence, residence permit, car inspection) or a warranty. Copy the dates from your contract: the price and how often you pay, the start, when the current term ends, by how many months it renews, and the notice period. Every item has a **Note** box for anything else.
- **Scan**, also behind the **+**, reads a photo or PDF of the contract with the local AI. It fills in only what it finds on the page; check every field before you save. The file isn't kept.
- Yusri works out the **last day to cancel**: the term end minus the notice period. If something is missing, it asks you to add it instead of guessing. Your contract says something else? Type the last day yourself.
- Within 30 days of a last day, the row turns red, a card appears on **Home**, and the day is in your phone's calendar if you subscribed to it.
- On a contract: **Price** saves a new price from a date (the old ones stay in its history), **Cancelled** records the day, how, the end date and whether the provider confirmed it, **Edit** changes what you saved, and **More** ends or removes it. Papers and warranties have **Edit** and **More** in the same place. A cancelled contract counts until its end date.
- Ask Yusri, such as *which contracts do we have?*: the answer lists them with their price and last day to cancel, from your own entries. *How much is the gym?* or *What does the internet cost us?* gives the price of that one.
- **Costs per year**, under the totals, shows what each contract cost in a year, with a CSV for your own papers.
- **Warranty:** open a receipt under **Purchases** and tap **Keep for warranty**, then choose the line.

Yusri knows no legal rules and gives no advice: it never says whether or how to cancel and writes no letters, because every provider has its own way. Children never see this page. Contract costs show in **Statistics** apart from shopping, so nothing is counted twice.

## Statistics

<img src="../images/statistics.jpg" alt="Statistics screens" width="220">

<sub>Screens from a made-up household.</sub>

Open **More → Statistics**. Choose once at the top, and every section follows:

**What stands out** sits at the top of the Overview, worked out by code from your own receipts and stock, with no AI:

- **A price jump:** a product cost clearly more or less at a shop than the 5 or more times before (at least 10%, and unusual for it).
- **A likely duplicate:** two receipts from the same shop with the same total, at most a day apart, from different photos. Check under **Purchases** and delete one if it was scanned twice.
- **Often thrown away:** a product thrown away at least twice and for 30% or more of what you bought in half a year, with "Buy a smaller pack?".

New findings show as a card on **Home** for two weeks. **✕** hides one for good. Yusri also learns how long a product usually keeps: once 3 earlier packs had a best-before date, a scanned receipt fills one in for it and says so. Check the pack.

At the top, the menu picks a section and **Filter** beside it narrows it. The Filter offers only what changes the open section:

| Section | Filter |
|---|---|
| Overview, Explore | Period (this month, last month, the last 3, 6 or 12 months, this year, all time, or your own dates with **Choose dates**), store, category, person |
| Prices | Store and category: which products are listed |
| Use and waste | Period, category, and the person who took it out of stock |
| Routines and tasks | Period, person, Types, How often, Stars and Sort; routine search above the list |

The sections:

| Section | Shows |
|---|---|
| Overview | Spending, receipts, average receipt, savings from coupons and discounts, what was thrown away and items bought, each with its change from the period before. Tap one to see what it counts: Total spent and Items bought open Purchases per item, Receipts and Average receipt per receipt, with the same period and filter, and the back arrow returns here. Below that, what stands out and spending over time |
| Explore | Any figure, grouped any way. See below |
| Prices | A product's price over time, per kilo or litre when you've entered the size of one item |
| Use and waste | What you consume and throw away, medicines expiring within 3 months, and prices not in the totals |
| Routines and tasks | How your routines are going this month, and who finished which tasks |

**Explore** answers your own questions. Choose what to **Show** (spending, savings, items bought or receipts) and what to group it **By** (category, store, product, month, week, day of the week or person). For example, savings by store, or spending by day of the week.

Tap a line to look inside it: a category opens its products, a store its categories, and a month or week its categories. Tap a chip's x under the filters to go back. **Download this view** saves exactly what you see as a CSV file.

**How the comparison works:** a period starting on the 1st compares with the same days of the month before, so 1 to 7 November meets 1 to 7 October. Any other dates compare with the same number of days just before. An arrow and a percentage show the change, and all time has no comparison. Weeks start on Monday.

**Show as a table** gives the exact numbers. Spending counts receipts only. Items added without a receipt appear separately under **Not in these totals**, because their prices aren't proven. When you filter by store or person, thrown-away value isn't shown, because stock doesn't record where it came from or who bought it.

## Purchases

Find **Purchases** under **More**; its second tab, **Prices**, is the price check. It's a list of everything you've bought, like the CSV file but inside the app: date, store, product, category, quantity, price, expiry and note, newest first. Items with no receipt are included, with ≈ on an estimated price. The page starts with the newest 2,000 lines; a search, a filter, an older month or **Show more** brings the older ones, and the total counts them all from the start.

Search for a product, store or note. A long list comes in parts: **Show more** at its end brings the next 300. **Filter** shows **Items** or **Receipts** (one line per receipt, with how many of its lines match and what they add up to; tap one to open it), and narrows by month, store, category, receipts or no receipt, and who added it. The line at the top counts what's shown and adds up the known prices.

**Tap a line to change it.** A line from a receipt opens that receipt. An item with no receipt opens a form where you can change or delete it.

**Found a mistake?** Open the receipt and tap the line that is wrong: the correction opens at that line. **Correct this receipt** opens it at the top. Change anything, and fields with * are still required. Your totals, stock and reminders follow the corrected version. Anything you've already marked as used stays used.

**Saved one twice?** Tap **Delete this receipt**. It leaves your totals and its stock is taken back.

## Import market data

<img src="../images/prices.jpg" alt="Comparing a purchase with market prices" width="220">

Find **Import market data** under **More → Settings → Data and backup**. Here you bring product and price lists as files and compare your purchases with them. Yusri fetches nothing from the internet: where the files come from is up to you.

**Bring a file.** Tap **Choose file**, or put the file into the import folder on the computer running Yusri, for example by USB. The page shows where that folder is and lists the files in it. CSV, TSV, JSON and Excel (`.xlsx`) files work. From Excel, Yusri reads the saved values of one sheet (the first, or the one you pick under **Sheet**); formulas aren't worked out again and macros never run. Save an older `.xls` as `.xlsx` or CSV first. A download from Open Food Facts (openfoodfacts.org) works as it comes: its names per language become one **Name**, German or whichever is filled most, and a product whose text runs over several lines stays one row.

**No list comes with Yusri.** Up to version 0.1.173 a German product list shipped with the app and a new home imported it by itself. Since 0.1.174 Yusri ships no data, and since 0.1.245 there is no way for it to import anything by itself at all: a new home starts with an empty product base, nothing is read or imported until you tap Import, and the list you want you bring yourself, like any other file. Market data shows the address where free product and price lists are published, each beside its own licence and its sources, with a button that copies it. Open it in your own browser, download a file, then choose it here and import it. Yusri still downloads nothing by itself: only that one step needs the internet.

**See how complete it is.** Yusri shows one bar per field: barcode, name, brand, pack size, category and price. Tick the fields to import. **Skip rows without a name** and **Only complete rows** leave weak rows out. Under **Columns** you can correct which column is what. For a price list with no market column, name the market in **Market for all rows**.

**Check the counts, then import.** Before anything is saved you see how many rows are new, updated, unchanged and skipped, and why rows are skipped. A file with 400,000 products takes about 15 seconds to read and another 15 to import.

**Each item is kept once.**

- The barcode says which item it is. Rows without a barcode are matched by name, brand and pack size, which is less certain; the page says how many.
- A newer file replaces the entry. An empty field never erases a value. An older file changes nothing, and the same file twice changes nothing.
- An item missing from a newer file stays, with the date of its data.
- Barcodes with a wrong check digit, codes for weighed goods and prices that can't be read are left out. A price more than three times the stored one, or less than a third, waits until you tick **Also take prices far from the stored ones**.
- A price is kept per item, market and kind. An offer ends by its date and never replaces the normal price. A file without an offer column can mark one in its category (*Angebot · Obst*); an offer with no end date counts for one week from its date, so an old leaflet offer isn't taken as a price. A row whose price can't be used (an offer that ended, a price that can't be read, no market) still brings its product, with barcode, name and size: the page lists these under **Kept without a price**, and **Leave these out completely** skips the whole row instead. A barcode column may be named anything with *ean*, *gtin* or *barcode* in it, such as `ean_barcode`.

Under **Why rows are skipped**, each reason has an ⓘ that explains it in plain words.

**Names in** says which language the file's names are in, **German** or **English**. An Open Food Facts file tells it by its columns (`product_name_de`, `product_name_en`); for any other file Yusri guesses from the words, and takes the app's language when the words don't tell. Change it before importing if it's wrong.

**Undo and Remove.** Under **Last imports**, **Undo** takes the newest import back exactly: what it added goes, and what it changed is as before. Every older import has **Remove**: what only that file brought goes, meaning entries and prices that no later file changed and no one corrected by hand; the rest stays. The import then shows as *removed*. Yusri asks first, as neither can be undone. Only an admin can undo or remove. Your receipts, stock and spending are never changed by an import, an Undo or a Remove. Values you typed by hand stay as you typed them.

**Scanning under Stock.** When you scan a barcode under **Stock → +** that is in your market data, the name, brand and pack size are filled in for you to check (*Filled in from your market data*). The name goes into the box of its language: on an English page a German name goes into **Name in German**, the main box stays empty, and you can save like that; Yusri adds the English name afterwards. Under the price boxes, small chips show the prices from your market data, each the price of one pack, such as *EDEKA 0.65 € / pack · 07/03/2026*, newest first, without offers that have ended. Tap one to use it: sold as pieces or packs, it goes into **Price per …**; sold by weight or volume, it becomes the price per kg or litre when the list knows the pack size, otherwise it goes into **Total price** as one pack. The total or the price per follows, and the *Price unknown* estimate goes away once a price is entered. Nothing is filled in by itself. Children don't see these prices.

**Correct an entry by hand.** Tap **Entries** under **Stored data**. Search by name, brand or barcode; **Filter** shows only entries **Corrected by hand**, with **No name** or with **No pack size**. Tap an entry to see its prices, and, as an admin, correct its name, brand, pack size or category, then **Save**. What you changed is marked **By hand**: a later import never changes it, and **Undo** or **Remove** leaves it alone. **Let files change it** removes that mark, so the next newer file can bring its own values again. The pencil beside a known entry under **Compare a purchase** opens the same form. Your **Same** and **Not the same** answers stay as they are.

**Fill in a scanned product.** Under Stock → **+**, a barcode none of your own products has, but an imported product list has, fills in its name, brand and pack size, with a note saying which file and date they came from. Check them, change anything, then add. Your own products always win, and nothing leaves the computer.

**Price check.** The **Prices** tab of **Purchases**, for admins: tap **Purchases** under **More**, then **Prices**, put it on the menu bar under **Menu bar** (on a computer it's in the side menu), or open it under **Stored data** in Import market data. You can also ask Yusri *Where could we buy cheaper?* First comes **Is this the same item?** A receipt and a price list rarely write a name the same way (*Kaesaufs.* and *Käseaufschnitt*), so Yusri asks about near names, at most three per product, most bought first. Tap **Same** or **Not the same**; a different pack size is said. Nothing counts before you say same. Your answer stays, also for later receipts and new lists, and **Undo** takes it back, there or on the product's page. An empty page says why it is empty and what to do.

Below, it lists every product you bought that the market data knows, in three groups:

- **Cheaper elsewhere**: a market lists it for less than you usually pay, with a small line of your own prices, the saving a year on the right (*≈ 7 € a year*), or *Saving not known yet* when there are too few purchases.
- **You already buy cheaply**: no market in your data is cheaper.
- **Not comparable yet**: the pack size is unknown or in another unit, so the prices stand side by side, with no saving. The row names the shop you bought it at (*ROSSMANN 4.18 € · dm 6.95 € · Pack size unknown*).

A card on top says **Possible a year: about N €**, the sum of those savings, if the prices still hold. Each comparable row also shows the price difference at its pack/unit scale, how many recent purchases support the typical price, and the market-data date; data older than eight weeks is flagged. When purchase history cannot support an annual estimate, the row says so instead of showing a made-up figure. Search and **Filter** (which group to show) are at the top. Products the market data doesn't know are only counted (*12 bought products without market data*), and the last line names the market files and their dates.

Tap a product for **You pay** and **Cheapest**, then up to three sentences: where it's cheaper (an offer with its last day, and the saving a year), how your price changed (*Up 20 % since March*), and your cheapest shop with how often you bought it there. Then a 12-month chart: your prices as dots coloured by shop, a thin line through them, each market's price as a dashed line (an offer dotted up to its last day). Then every price with its date, and your own last price with its shop and pack size. **Cheapest** names your own shop (*ROSSMANN · what you paid*) when you already pay least.

**Pack size unknown?** Tap **Add pack size**, or the pencil beside your own price, and type what one pack holds with its unit (ml, l, g, kg or piece); the market's size is shown as a hint. It's kept on the product, your receipts stay as they are, and from then on purchases without their own size are compared at that size. An admin corrects a market entry's pack size the same way, with **Correct** (the pencil): a number and a unit, no free text.

**Scan to confirm** reads the barcode of the pack in your hand. It is the one in the list: the two are **identical**. The list knows it under another name: Yusri asks. It isn't in the list, or comes from a shop's scale: it confirms nothing, and you answer by the name.

**A shop's own brand** (*ja!*, *Milbona*) has a barcode of its own, and another shop sells something like it, never the same thing. The button then says **Similar** instead of Same, and the prices are compared per kg, litre or piece only. A similar product without a pack size in the list isn't compared at all.

**After Same**, one tap takes over the list's pack size when yours is unknown (*Use 500 g as pack size*). Undo or **Not the same** takes it back too, also later and on another device, unless somebody changed it since.

**Same product** (folded) shows how sure each match is (identical, confirmed by you, similar, probably the same) and the market entries taken as this product, with **Not the same**, and asks **Is this the same item?** for a similar name.

How the figures are worked out, all by code:

- You usually pay the middle of your last 3 prices. Prices are compared per kg, litre or piece, or per pack when every pack you bought had the same size (shown with that size, such as *1.79 €/250 g*). A pack price is never compared with one of another or an unknown size. Purchases without a size stay in the history, marked *Pack size unknown*, but out of the figures (*based on 3 of 4 purchases*).
- The groups, the order and the saving a year come from normal prices only. A cheaper offer is named (*Offer: Rewe 1.00 € until …*), never counted, and the saving says what it stands on: *About 3 € a year less if you buy at Lidl at the normal price of 2.99 € (you usually pay 3.19 €).*
- Only receipt lines in euros with a price, and items added by hand with a typed price, count; never estimates, refunds or bottle deposits.
- A saving a year needs at least 3 purchases spread over 60 days or more in the last year (a younger product is scaled to a year) and isn't named under 2 € (*under 2 € a year*).
- A market price older than 26 weeks is shown greyed as *old* and doesn't count; one older than 8 weeks *may be out of date*. An offer that ended is never shown; one with no end date counts for 14 days from its date. Under 3 purchases the page says *based on N purchases*.
- Children never see the price check.

## More

**More** is a menu. **Settings** stands first, then the pages that are not on your bar, by topic: **Family**, **Stock and
shopping**, and **Money**.

| Row | What's there |
|---|---|
| Children, Statistics | Your data. Children also sets how early check-up reminders come |
| Products | Two tabs: the products (every product saved, to correct its details) and **Names** (every product and category in your home's two languages, once called Stock translation) |
| Purchases | Two tabs: the purchases (everything bought) and **Prices**, the price check (admins, unless shared). A child never sees this row |

### Settings

**More → Settings** is one list, sorted by what a setting is about, and each stands in it once. The search at the top also
finds a setting inside a page: *PIN*, *week* or *deposit* each lead to the right one. On a wide screen the list stays beside
the page you opened. **Household** and nearly all of **Yusri** are only for admins; a child sees only their own.

| Group | Row | What's there |
|---|---|---|
| You | Your name | Your colour, icon and PIN, and the devices you are signed in on |
| This device | Appearance and language | Theme, colours, light or dark, text style and size, movement, and the language you read |
| This device | Menu bar | Tick up to 4 pages for the bar, such as Routines. Drag a page by its dots, or use the arrows, to set the order on the bar and under More. On a computer the side menu on the left also shows the next pages in that order, as many as fit the window's height. It's saved per person |
| This device | Notifications | What this device tells you while Yusri is closed, for every grown-up; how early Yusri reminds everyone (admins) |
| Household | People | Family members, what each may do, and trusting this device for the children |
| Household | Country and currency | The country, the second language and the first day of the week |
| Household | Shopping days | Your shopping days, one or several, and the reserve |
| Household | Bottle deposit | Which words mean Pfand, and whether deposit and money back count as spending |
| Household | Home extras | Small features that need no internet, each with a switch |
| Household | Photo screensaver | Photos, albums and the display while a tablet rests |
| Yusri | AI model | See what fits this computer, install or switch models, memory kept free, and optionally an AI server on your network |
| Yusri | Connected features | The few features that need the internet, each with a switch |
| Yusri | Data and backup | Backup first, then a second copy, taking your home elsewhere, storage, lists to download, data health, market data and training data |
| Yusri | Where your data lives | Which computer keeps your home, and the addresses for the other devices |
| Yusri | About Yusri | The version, and how much room Yusri takes on the computer, part by part: your data, market data, backups, files you brought, exports and the app itself. It also shows the free space on the disk and the size of the AI model, the licence, the open-source packages Yusri is built with, and **Open the docs** (on GitHub, so it needs the internet). The folder your data sits in on the computer, and how many receipts, products, people and market prices you have, are shown to an admin only |

### People and the admin

The first grown-up added to the family is the **admin**. When an admin adds a person under **More → Settings → People**, the form asks for a full name, a unique nickname of up to 8 characters, and optionally a birth date. Yusri uses the nickname everywhere in the app; the full name is kept for account management. Adding a birth date creates a child profile and its standard check-up schedule. Tap a person to change their full name, nickname or language, make them an admin too, update a child's date, or **Remove profile**. Everyone else sees nicknames and who the admin is.

- There is always one admin. To hand it over, make someone else an admin first.
- A child can't be an admin.
- You can't remove your own profile.
- A removed profile leaves the sign-in page. Everything it saved stays. Its open tasks, coming appointments and routines go to the whole family. Adding the same full name again brings the profile back.

Yusri has no passwords. Choosing your nickname signs the phone in as you; a personal PIN (below) makes sure only you can choose you.

### Personal PIN and children (optional)

Choosing a name signs that phone, browser or laptop in as that person. **More → Settings → My profile → Your PIN** lets any grown-up add a
PIN of 4 to 8 digits, typed twice, with an eye to show what you typed; changing or removing it asks for your current one, signs your
other devices out and stops your reminders there, while this device stays signed in for as long as it was. Then choosing you asks
for it **once on each device**, which stays signed in for 30 days (untick **Stay signed in** on a phone that isn't yours: it
signs out when the browser closes). Ten minutes before the sign-in ends, Yusri asks whether to save what is still unsaved on the page. After the end nothing of it stays on the device. Choosing yourself again on your own phone never asks. A private window or another browser asks again.

| Once anyone has a PIN | |
|---|---|
| A device that isn't signed in | Sees only the list of names and nothing else |
| Only admins open | People settings, Data and backup, AI model, Connected features, Home extras, Where your data lives, the household's settings, every download |
| Children (a person with a birth date who isn't an admin) | Never see money (Statistics, Purchases, Market), the Children pages or settings, not even through Ask Yusri, and can't delete anything |

- **What a child may do:** under **More → Settings → People → the child**, an admin picks one level per page. Calendar: Hidden, See, Tick tasks, Add, or Add, edit and delete. Routines: Hidden, See, Tick done, or Everything. Shopping list: Hidden, See, Tick, Add and tick, or Everything. Stock, Bins, Products and Stock translation: Hidden, See or Change. Ask Yusri and Scan receipts: On or Off. A hidden page disappears from the menu bar and More, and its buttons for changes go away below the level that allows them. At first: Calendar See, Routines Tick done, Shopping Add and tick, Stock and Bins See, Products and names Hidden, Ask On, Scan Off.
- **What another grown-up may do:** the same card for a standard (non-admin) grown-up has three more rows: Contracts and papers (Hidden, See, Everything), Statistics (Hidden, See) and Price check (Hidden, See). A grown-up starts with contracts and statistics open, as before, and Price check hidden until you open it. Children never reach these three, so the rows are not shown on a child's profile.
- **Whose entries a person sees:** under the levels the card shows everyone in the home, one icon each. A lit person means this account reaches that person's entries: what is assigned to them, their appointments, and anything tagged for several people that names them. Tap a person to turn them on or off; it saves at once, and what falls out of reach disappears from that account's calendar, routines and Home with the next page it opens. The person's own icon is always lit and can't be switched off, and an admin's profile has no list because an admin reaches the whole home. To begin with, a grown-up has the children lit and a child only themselves. What the whole family shares, with nobody named, always reaches everyone and is not in the list. Only an admin can change it.
- **An entry for several people:** in an event or task, tap one or more names under **For whom**, such as both parents for a child's dentist appointment. Only they see it; the child doesn't. None chosen means everyone.
- A child sees only their own plans and the family's, never another person's, and none on Home when their Calendar is hidden.
- **Trusted devices:** once anyone has a PIN, a profile without one (a child's, or a grown-up's without a PIN) can only be chosen on a phone or tablet an admin trusted under **More → Settings → People → This device**. On any other phone it's greyed out, so a phone on your Wi-Fi can't simply choose a child and look around.
- **Sign out on this device** (at the end of My profile under **Your devices**, and on the page you get by tapping your name at the top): the next person chooses their name again. Your ticks that still wait are sent first, and this device gets no more of your reminders.
- **Sign out on other devices** (My profile → Your devices): says on how many other devices you're signed in and ends those, for example a phone you used at a friend's. This phone stays signed in. Within about ten seconds an open page of yours closes there, with anything half typed, and your reminders stop on those devices. A device with no connection notices it once it reaches Yusri again. An admin can sign anyone out everywhere under **More → Settings → People → that person**.
- **A lost phone:** signed in as somebody without a PIN, it stays signed in, also when others set one, until an admin opens **More → Settings → People → that person** and taps **Sign … out everywhere**.
- **Give every admin a PIN.** Otherwise anyone can still choose an admin.
- After 5 wrong tries, everyone waits a minute. For the PIN that was tried, each further 5 wrong tries doubles the wait (2, 4, 8 … minutes, at most an hour), so nobody can guess a PIN by trying them all. That person's right PIN starts again at a minute; it clears no wrong tries at anybody else's.
- Forgot it? Another admin opens your row under People and removes your PIN. If no admin remembers theirs: on the computer running Yusri, stop it and run `.venv/bin/python -m household reset-pin` (on Windows `.venv\Scripts\python -m household reset-pin`), which removes every PIN, then start it again.

A PIN keeps curious guests and children out. It isn't protection against an attacker: plain HTTP on the home Wi-Fi can be read by someone on it with the right tools (HTTPS below closes that), and whoever has the computer has the data.

### HTTPS (optional)

Plain HTTP on the home Wi-Fi keeps working, and nothing needs setting up. With HTTPS, phones can also add Yusri to the home screen, keep the shopping list in the shop, read barcodes live from the camera and get notifications. **More → Settings → Where your data lives** lists every address that works, best first, each with a **Copy** button, and marks the one to use with **Use this one on your phones**:

| Address | What it needs | Internet |
|---|---|---|
| **Anywhere** (`https://<name>.ts.net`) | A Tailscale account, the Tailscale app on this computer and on every phone, and **Remote access** on under [Connected features](#connected-features) | **Yes**, a connected feature |
| **At home · secure** (`https://<address>:8443`) | [Caddy](https://caddyserver.com/docs/install) installed once. Yusri's own certificate, made on this computer, no accounts | **No**, it works on a computer that is never online |
| **At home · simple** (`http://<address>:8080`) | Nothing. Always works, but without the home screen app, the list in the shop and notifications | No |

With the start script, an admin switches **At home · secure** on there; it starts the next time Yusri starts, and the start script then starts Caddy (port 8443), and Tailscale Serve while Remote access is on, beside plain HTTP. With Docker: `docker compose --profile https up -d`, with `HOUSEHOLD_ADDRESS` set; the page then shows it once Caddy made its certificate.

**Remote access on and off without touching the computer.** Set up Tailscale Serve once on the computer: `sudo tailscale set --operator=$USER`, then `tailscale serve --bg 8080`; it stays on after restarts. From then on, **Remote access** under Connected features decides at once: while it's off, Yusri doesn't answer its Tailscale address, so nobody gets in that way; switched on, it works straight away, with no restart. With Docker, put the computer's Tailscale name in `HOUSEHOLD_TAILSCALE_NAME` (it's shown by `tailscale status`), because the container can't ask Tailscale itself.

With Caddy, each phone trusts Yusri's certificate once. Open **Where your data lives** on that phone and tap **Download the certificate** (it appears after the first start with HTTPS). **Trust it on a phone** shows these steps there too:

- **iPhone:** Settings → General → VPN & Device Management → *Yusri at home* → Install. Then Settings → General → About → Certificate Trust Settings → switch on *Yusri at home*.
- **Android:** Settings → Security → Encryption & credentials → Install a certificate → CA certificate → pick `yusri-root.crt` (menu names differ a little by phone maker).

Then open `https://<the computer's address>:8443`. The lock shows it's secure. If it keeps loading on a Linux computer, its firewall lets the usual port through but not 8443 (Yusri's Caddy uses TCP only, never HTTP/3 over UDP, so a TCP rule is enough): allow it for the home network only, for example `sudo ufw allow from 192.168.1.0/24 to any port 8443 proto tcp`. Use your network as `ip -4 addr` shows it on the computer: `192.168.8.64/22` means `192.168.8.0/22`.

**On an iPhone it works in a private tab, but not in normal Safari?** Safari still holds old data for that address from an earlier visit. On the iPhone: Settings → Apps → Safari → Advanced → **Website Data**, search for the computer's address (such as `192.168.1.20`), swipe left on it and tap **Delete**. Close Safari fully and open the address again. This only clears Safari's data for Yusri; the home-screen icon keeps its own.

With HTTPS on, a phone can also:

- **Add Yusri to the home screen**: on an iPhone, Safari's Share button → Add to Home Screen; on Android, Chrome's menu → Install app. It opens like an app.
- **Share → Yusri** (Android only, once Yusri is installed; iPhones don't offer web apps in the Share menu, so there use Yusri's own photo and file buttons): share a receipt photo, a PDF or a calendar file from another app straight to Yusri. It asks whether it's a receipt or a plan, and opens the right page. The file stays on the phone until then.
- **Get notifications** while Yusri is closed, if an admin switched on [Web Push](#connected-features). Without it, the phone's own calendar reminds you ([Calendar on the phones](#calendar-on-the-phones)).

### Connected features

Yusri is offline first: everything except the features on this page works with no internet, and nothing leaves the home until an admin switches one of them on. **More → Settings → Connected features** lists the few optional features that need the internet. Each is off until an admin switches it on, there and nowhere else. Its ⓘ says in plain words:

- what leaves the home,
- who sees it,
- what they can and can't read,
- how to switch it off (which undoes what it set up).

**Check the internet** only tests whether this computer can reach the internet: it opens one connection to Google's push server (Apple's if Google doesn't answer), sends no data and hangs up, and only when you tap it. A working connection doesn't mean Yusri uses it: Yusri never looks up weather, news or prices, and only the connected features switched on here go online. Without the internet the extras wait, and everything else keeps working.

| Extra | What leaves the home | Who sees it |
|---|---|---|
| **Remote access (Tailscale)** | The computer's and the phones' internet addresses and names, to connect them; the certificate request | Tailscale, and Let's Encrypt for the certificate (the computer's Tailscale name appears in a public certificate log). Yusri's pages and data travel encrypted end to end, which they can't read |
| **Push notifications (Web Push)** | A message to the phone through its maker's push service: with **No content** nothing at all (the phone says *Yusri has a reminder for you*), with **With reminder text** the task's or appointment's title, encrypted for that phone | Apple, Google or Mozilla see that a message went to a phone, and when. They can't read the text: only the phone can open it |

With **Web Push** on, an admin chooses what a message carries, and **Notify me on this device** under **More → Settings → Notifications** switches it on for each phone (over HTTPS; on an iPhone, open Yusri from the home screen first). Under **What sends one** each phone chooses, keeping at least one: **Today's list** (once in the morning), **Task alerts** and **Appointments** at the alert time set on each (an appointment with a time and none: an hour before), and **Bins** at the bin settings' alert time. Everything but Bins starts on. If the phone also has the calendar link, its calendar rings the same alerts, so leave one of them off. Notifications also arrive away from home. On a device several people use, only the person who is signed in gets reminders; yours come back when you sign in there again. **Send a test** shows what it looks like. **Stop on this device** stops them on that phone only; other devices keep theirs. If notifications for Yusri are off in the phone's settings, or the feature was switched off and on again, the page says so and shows **Notify me on this device** again. When your sign-in on a device has run out, a message there only says that there is a reminder and to sign in; after 30 days nothing more comes. Signing out stops them at once.

### Home extras

**More → Settings → Home extras** has five small features a family may switch on. Each is off until an admin switches it on, and Yusri works the same without it. None needs the internet, so none is a connected feature.

| Extra | What it does |
|---|---|
| **Home Assistant** | Home Assistant reads a short summary from Yusri with a token: the bins to put out tonight and tomorrow, how many items expire within 3 days (food names only), tasks due today per person, the next check-up to book, imported plans for tomorrow, the list count, and the weekly summary when it's on. No prices, medicine names, notes or receipts. Yusri never calls Home Assistant and never waits for it |
| **Use soon** | A Home card lists the food that expires within 3 days (never a medicine). Tap **Ideas** and the AI suggests two dishes with them. An answer with a number the items don't hold isn't shown, and nothing is saved |
| **Cheapest shop** | Under Statistics → **Prices**: which shop would have been cheapest for your usual basket (what you bought at least twice in 90 days), per kg, litre or piece, compared only on the products every shop had. Code only |
| **Weekly summary** | A Home card on Sundays: this week's spending, what was thrown away and routines kept, the children's next check-ups, and next week's bins and imported plans. Every number is counted by code |
| **Kids' mode** | A child's Home also gets a My stickers card: their routines as stickers, one per planned day of the last week, with how many days in a row. Home keeps the same layout as everyone's; a child sees only what their permissions allow, upload stays away, and never money |

**Linking Home Assistant.** Switch the link on. The card shows the lines for Home Assistant's `configuration.yaml` with the token filled in, and a **Copy** button. Paste them and restart Home Assistant: a sensor *Yusri bins tonight* appears, and the automation sends a notification at 19:00 when bins go out tonight.

- **The address on the card** is this computer's home address over plain HTTP (never `localhost`, which inside Home Assistant's own Docker container would be that container, and never the HTTPS address, whose local certificate Home Assistant doesn't trust). It works whether Home Assistant runs on this computer, in Docker or on another computer at home.
- **Paste at the end of the file.** The automation part starts with `automation yusri:`, so it sits beside the `automation: !include automations.yaml` line most setups already have. If the file already has a `rest:` line, add only the lines under it to that one.

**A card for your dashboard.** Below the lines, the card gives a second block: a Markdown card in your language that shows everything Home Assistant gets. In Home Assistant open your dashboard, tap ✎, then **Add card → Markdown → Show code editor**, replace what is there with the block and tap **Save**. The sensor's own value is only the number of bins out tonight, so a plain entity card shows just that number.

The card shows when Home Assistant last read the summary. **New token** stops the old one at once; switching the link off forgets the token.

```yaml
rest:
  - resource: http://192.168.1.20:8080/api/ha/summary   # this computer's address, as on the page
    scan_interval: 300
    headers:
      Authorization: Bearer <the token from the page>
    sensor:
      - name: Yusri bins tonight
        unique_id: yusri_bins_tonight
        value_template: "{{ value_json.state }}"
        json_attributes: [bins_tonight, bins_tomorrow, expiring_3_days, expiring_items, tasks_today, next_checkup, plans_tomorrow, on_list, digest]

automation yusri:
  - alias: Yusri bins tonight
    triggers:
      - trigger: time
        at: "19:00:00"
    conditions:
      - condition: numeric_state
        entity_id: sensor.yusri_bins_tonight
        above: 0
    actions:
      - action: notify.notify
        data:
          message: "Bins tonight: {{ state_attr('sensor.yusri_bins_tonight', 'bins_tonight')['en'] | join(', ') }}"
```

### Colours

Yusri starts in **Burgundy**. The page colours come from **More → Settings → Appearance and language** (see *Schedule-first Home and Appearance* above): seven palettes, and light, dark or the same as your device. Your **personal colour** (one of 17) is saved on your profile and shows behind your icon on the sign-in page; it doesn't recolour pages or calendar entries, which have their own **Family board colors**. Adding Yusri to the home screen takes the colour picked on that phone; an icon already there keeps its colour, so to change it, remove the shortcut and add it again. **Your icon** (one of 145 in groups: faces, animals, birds, cars and travel, nature, food, sport and fun, symbols) puts an animal or symbol beside your name on the sign-in page instead of your first letter, in your colour.

Pages are calm: a quiet background and plain cards. Your palette colours the buttons and what is highlighted, and under More each page has a small icon in its own colour. Seasonal themes keep their pictures. Home, every other page, and any page that refreshes after a tap or a new week appear at once. If your phone has **Reduce Motion** switched on, nothing moves, and jumps to a section don't glide. Every colour, light or dark, keeps text at least 4.5 times brighter or darker than what's behind it, and every button that shows only an icon has a name a screen reader says.

### Country (currency and receipts)

Choose your home's **country** when you add the first person, or later under **More → Settings → Country and currency** (admins). It sets two things at once: the **money** and the **language receipts are read in**. Choose where you shop, not the app's language: a family in Germany with Yusri in English picks **Germany**, so receipts are read as German receipts, in €, with the day first in dates, and every name gets its English word too.

| Country | Receipts | Money |
|---|---|---|
| Germany, Austria | German | € |
| Switzerland | German | CHF |
| United Kingdom | English | £ |
| Ireland | English | € |
| United States | English (month first in dates) | $ |
| Australia | English | A$ |
| France | French | € |
| Spain | Spanish | € |
| Saudi Arabia, UAE, Egypt, Kuwait, Qatar, Bahrain, Oman, Jordan, Morocco, Tunisia, Lebanon, Iraq | Arabic (right to left) | their own |
| Another country | as printed | you choose |

Changing the country later: the currency is locked once any price is saved, and the main and second language are locked as soon as the home is created. Only a country that keeps the main language (Austria or Switzerland for a German home) can still be chosen. The country card says so.

**Another country** covers every place not on the list: English as the main language, receipts read as printed (month first in dates), no check-up schedule filled in, and the currency is your choice from the whole list (about 150, including yen with no decimals and dinars with three). Amounts are kept exactly in the currency's smallest unit; Yusri has not yet been measured on receipts in those currencies, so check every amount before saving. Under **Second language** you pick the one language names are translated into. A home never has more than two languages. French and Spanish pages have not been read through by a native speaker yet: if a word sounds wrong, please tell us.

Everyone else sees the country under **More → Settings → Appearance and language**. Once a price is saved the currency is fixed, so old amounts keep their meaning: then only countries with the same currency are offered. Yusri doesn't convert money, so enter a foreign receipt in your home currency.

## AI model

**More → Settings → AI model** shows your computer's memory and every model that can read receipts.

**For this computer** names the model that suits this computer's memory and says why. A new home starts with it: on a
computer with 16 GB or a graphics card that is `qwen3.5:4b`, the best tested model; on an 8 GB laptop a smaller one,
`qwen3.5:2b`, so the rest of the computer keeps room. Each model also shows about how long a receipt takes on this
kind of computer, measured or marked as an estimate until it has been measured. An existing home keeps the model it has.
Without a graphics chip a receipt takes minutes (about 6 with `qwen3.5:2b` on an 8 GB laptop); the page then says so
and suggests an AI server (below), and Yusri waits up to 10 minutes for each step instead of 3.

**Memory** shows what is free now and two settings:

- **Keep free for other programs** (2 GB, or 1 GB on computers with 8 GB or less, unless you change it): the AI doesn't start if that would leave less free,
  and the screen says so instead of slowing the whole computer down. Close other programs, choose a smaller model or
  keep less free.
- **Keep the model loaded after use** (10, 30 or 60 minutes, 10 unless you change it): after the last answer the
  model stays in memory this long, so the next one is quick. It is never shorter than one whole read: while a receipt
  is read, the model stays loaded until its last step is done.

| Label | Meaning |
|---|---|
| Fits well | Runs comfortably |
| Fits, but tight | Runs, but other apps may slow down |
| Too big for this computer | Can't be installed here. Memory decides this, not disk space |

The model in use comes first. **Free up memory** takes a model out of memory without deleting it, and it reloads when next needed. **Remove** deletes it from disk. Each model shows how it scored on test receipts and on yours. A model marked "Not tested" may read receipts less well, so check its results closely at first.

### Any model, tested here

The list is only a suggestion. Under **Another model** type any model name from [ollama.com](https://ollama.com/search?c=vision), for example `llava:13b`, and tap **Install**: it downloads with its progress, and Yusri checks it can read pictures. A model that can't is marked "That model can't read images" and never suggested.

**Test** reads 5 made-up receipts with a model (never your photos), on this computer or the AI server, and keeps how many lines it got right and the seconds per receipt: "Tested here: 35 of 38 lines right, 29 s per receipt". Test the model you use too. Only when a tested model beats it on the same test does the page suggest switching, for example "qwen3.5:4b read 4 more lines right and was 12 s faster per receipt on the same test", with **Use**. You decide. Every result is kept, so a later model is compared with the same test. A test that runs while someone scans a receipt lets the scan go first, one test receipt at a time.

### Preparing receipt photos (optional)

Under **More → Settings → AI model → Preparing receipt photos**, an admin can switch on steps that run before the AI reads a photo: **Find the receipt** (cut away the table), **Straighten it**, **Sharpen faded print**, and **Long receipts in pieces**. All are off at first: switch on only those the benchmark showed help on your computer. **Read twice when it doesn't add up** reads a doubtful receipt once more; the review then marks only the lines read differently, for example "A second reading saw 2,79 €: check the price".

**When it still doesn't add up, ask a bigger model** names a bigger model, installed on this computer or on the AI server (for example `qwen3.5:9b`). Only a receipt whose lines still don't add up after everything else goes to it, so it costs time only then. Its reading is kept only if it adds up; the review says which model read it, or that it couldn't fix it either. Leave it empty and it never happens.

### Learned from your receipts (optional)

The AI model still reads every receipt photo; after that, two small helpers learn from the receipts you've saved, on this computer, with no AI, and look only at the printed text of each line. **Learned product matcher** suggests the product for a receipt line printed a little differently from before ("BIO VOLLM. 1,5% 1L" is your "Bio-Vollmilch"), as the first suggestion, with the reason: "Probably Bio-Vollmilch: from 6 earlier REWE receipts". You still tap it. **Learned categories** sorts the lines your receipts already settle, so the AI is asked about fewer lines, or none. The bottle deposit is still recognised by its words.

Both are off until an admin switches them on under **More → Settings → AI model → Advanced settings → Learned from your receipts**. **Test on our receipts** first: it learns from your older receipt lines and tests on the newest fifth, and shows how many each way got right and how many it got wrong while sure. Switch a helper on when it does better than today's matching.

What Yusri learns from, in short: only what you confirmed (saved receipts, stock, best-before dates), never photos, which are read and dropped. It learns on this computer, and nothing it learns leaves the home. The details are in [How Yusri learns](../LEARNING.md).

### Which model, and fine-tuning your own (optional)

Ask **Which model are you?** or **Where does the AI run?** and Yusri says the model it uses and the computer it runs on, straight from this page's settings.

Yusri never trains an AI model itself. If you want the same open model to learn your family's own words or receipts, you can do it by hand at home: ask Yusri **How do I fine-tune a model on our data?**, or follow [Fine-tuning by hand](../FINE_TUNING.md), with every step for a Mac, Linux or Windows.

### Training data (optional)

**Off unless an admin switches it on.** Most families never need it; with it off, nothing changes. It's for a family
that wants to fine-tune its own model later. Open **More → Settings → Data and backup → Training data**. Each card says one short
line; its **ⓘ** beside the title explains the rest:

- **Collect training data** → **Switch on**. Ask Yusri then shows **✓** and **✗** under each answer. Tap ✓ when Yusri
  understood you. Tap ✗ and choose what you meant from the short list, then **Save** (or *Not sure*). That's all:
  nothing in your data changes. Only grown-ups' own questions are kept; **a child's questions are never collected**.
- **Keep receipt photos for training** → **Switch on** (a separate choice, asked again). From then on, each receipt
  you **confirm** keeps its photo with what you saved: store, date, total and items. A scan you throw away is never
  kept, and nor are PDFs or a child's scans.
- **Collected so far** counts the checked questions (about 200 are worth training on) and the receipts with a photo
  (100 to 200), and how much room they take. **Delete everything collected** removes every ✓ / ✗ and every kept
  photo, after asking. Your questions and receipts themselves stay.

**What stays private.** Everything stays on Yusri's computer, in the data folder (`training/receipts`). Kept photos are
**never** in backups, the move-out file, CSV exports or any upload, and Yusri never sends them anywhere. Receipt photos
can show card digits, a loyalty number or your address: treat the folder like the photos on your phone. Because they
aren't in the backup, a move to a new computer leaves them behind: copy the `training` folder yourself if you want
them there. The ✓ / ✗ marks are in the database, so they move with the backup. When there's
enough, [Fine-tuning by hand](../FINE_TUNING.md) shows how to export it from a copy and train, and how someone could
**share a receipt model for their country** safely.

### An AI server on your network (optional)

Yusri and its AI run on one computer, and that is all a family needs. On a computer without a graphics chip, though,
a receipt takes minutes (about 6 on an 8 GB laptop). If you have a stronger machine that is always on, such as a
server, a PC with a graphics card or a Mac, it can do the AI work instead: Yusri stays where it is, and only the
reading of receipts, booklets and typed requests goes to the AI server. It needs nothing but Ollama.

**Set up the AI server**

On Yusri's **More → Settings → AI model**, open **Set up an AI server** and choose the system the AI server runs. With Yusri at
`192.168.1.5` as an example, the page shows:

1. **Install Ollama on the AI server.** On a Mac or Windows, download it from
   [ollama.com/download](https://ollama.com/download) and open it once. On Linux the next step installs it for you.
2. **Run the setup on the AI server.** Open Terminal there (on a Mac: Cmd+Space, type Terminal), paste the one line
   from the page and press Enter. The line fetches the setup script from Yusri itself, so nothing needs copying by hand:

   ```bash
   curl -fsSL http://192.168.1.5:8080/api/ai-server/script.sh | sh -s -- 192.168.1.5
   ```

   On Windows it is one PowerShell line, run as administrator. The script asks before each step: let Ollama listen on
   the network (on a Mac it restarts Ollama for you), let only Yusri's computer through the firewall, and download the
   model if it isn't there yet. It refuses an address that isn't on a home network, saves what was there before, and
   shows **the AI server's own address** at the end. **Download the script** on the page gets the same file.
3. **Connect Yusri to it.** Tap **Find AI servers**: Yusri knocks once on Ollama's port at each address in your home
   network, only when you tap it, and lists what answers. It reads how wide your network really is, so a mesh router's
   `/22` is searched whole; if your network is too big to knock on address by address, Yusri searches the part around
   this computer and says so, and you type the address instead. Tap one to check it. Or type the address the script showed
   and tap **Check**. Lost the address? On a Mac: System Settings → Wi-Fi → Details. On Linux: `hostname -I`. On
   Windows: `ipconfig`, the IPv4 address.
4. **Switch it off again.** Tap **This computer** on the AI model page, then paste the **Switch it off again** line on
   the AI server (`… | sh -s -- --off`, or `-Off` on Windows). Ollama listens only on that machine again, the
   firewall rule goes, and an earlier `OLLAMA_HOST` comes back, unless it was already open to the whole network: then it is removed.

Yusri never installs anything on another computer by itself: you paste the line, and the script asks first.

**Do it by hand instead** (folded away on the same page), with Yusri at `192.168.1.5`:

| Step | macOS | Linux | Windows |
|---|---|---|---|
| Install Ollama | [ollama.com/download](https://ollama.com/download), open it once | `curl -fsSL https://ollama.com/install.sh \| sh` | [ollama.com/download](https://ollama.com/download) |
| Listen on the network | The app's **Expose Ollama to the network** setting, or `launchctl setenv OLLAMA_HOST 0.0.0.0:11434`, then quit and open Ollama | A setting file for the `ollama` service (`systemctl edit ollama`, `Environment="OLLAMA_HOST=0.0.0.0:11434"`), then restart it | `[Environment]::SetEnvironmentVariable("OLLAMA_HOST", "0.0.0.0:11434", "User")`, then quit and open Ollama |
| Only Yusri's computer in | A packet-filter rule for port 11434 (the macOS firewall itself only knows apps) | `sudo ufw allow from 192.168.1.5 to any port 11434 proto tcp` | `New-NetFirewallRule ... -LocalPort 11434 -RemoteAddress 192.168.1.5 -Action Allow` (as administrator) |
| A model | `ollama pull qwen3.5:4b` | `ollama pull qwen3.5:4b` | `ollama pull qwen3.5:4b` |

Ollama has no password: anyone on the network who can reach port 11434 can use it, which is why the firewall step
matters. On a Mac the listening setting and the firewall rule last until it restarts; run the line again after a
restart, or use the app's own **Expose Ollama to the network** setting, which stays.

**Choose it in Yusri:** an admin opens **More → Settings → AI model → Where the AI runs**, taps **AI server on your network**,
types the address and taps **Check**. Yusri tries it first and saves it only once it answers; if it doesn't, nothing
changes and the page says so. Only home addresses are accepted, such as `192.168.1.20`, `10.0.0.5`, a name ending in
`.local` or the router's name for a machine; an address on the internet is refused, so a typo can't send family data
outside the home.

- **The model there** comes from what is installed on the server: the best tested one it has, such as `qwen3.5:4b`,
  even when this computer uses a smaller one for itself. This computer keeps its own model as the fallback.
- **Check** shows whether it answers, its Ollama version, how many models it has, whether the model reads images,
  and a short speed test of at most 10 seconds. Yusri also checks it by itself every minute.
- **Models on** switches the model list between this computer and the server: install, choose, free and remove
  models there just as here. The server's memory isn't known here, so models there show "Memory there not known".
- **If it doesn't answer** (switched off, asleep, the network down), this computer's own model does the work and the
  screen says "The AI server didn't answer, so this computer is reading it, more slowly". Once it answers again, it
  is used again. If this computer has no model either, every screen still works without the AI.
- **If the chosen model isn't installed there**, Yusri says so instead of quietly using another model.
- **Last answer** shows which machine and model answered the last receipt or question, so you can compare them.

**Privacy:** receipt and booklet photos and typed requests then cross your home network unencrypted, because Ollama
speaks plain HTTP. Use this only on a network you trust. Nothing goes to the internet.

## Backups, and taking your home elsewhere

Your data lives on this computer, so keep a recent copy somewhere else.

### How much room Yusri takes, and where

**More → Settings → Data and backup → Storage** (admins) shows how much Yusri takes on this computer: your data (the database), the backups, the copies before updates and other files, and how much of the disk is still free. The page's **ⓘ** shows where each part is, with the full path and a copy button. The paths are read from the running app, so they're right on any computer; in Docker it names the folder on the server (and `/data` inside Docker). AI models are kept by Ollama, not in this folder. You can also ask Yusri: "How much space does Yusri use?" or "Where are my backups?" When the disk is full, every save says so and nothing you typed is lost: make room on the computer and save again.

### Backups Yusri makes by itself

- **Every day:** the first time anyone opens Yusri on a new day, it makes that day's backup. It keeps the last 10 backups, yours and the daily ones together; an admin can choose 3, 5, 20 or 30 instead under **More → Settings → Data and backup → Storage → Backups to keep** (fewer removes the oldest at once, after asking). **More → Settings → Data and backup** shows when the last automatic one was made.
- **Before an update that needs it:** when a new version changes how the data is stored, Yusri first saves `before-migration-v<old>-to-v<new>-<time>.db` in `data/backups`. These are never removed by themselves. Other updates make none, so tap **Make a backup** yourself before you update. When an update went well, **Storage → Clean up backups** keeps only the newest backup and the newest copy before an update and deletes the older ones (it says how many and how much room first; your data and the second copy stay).
- **A second copy:** all of these live on the same disk as your data, so a broken disk takes both. Under **More → Settings → Data and backup → Second copy**, an admin can type a folder: a USB drive (for example `/media/usb` on Linux, `/Volumes/USB` on a Mac, `E:\` on Windows), a second disk, or a folder another computer syncs. Every backup is then also copied there, keeping as many as Backups to keep. The page shows the last copy, or why it failed, for example when the drive is unplugged. The folder must already exist; Yusri never creates it, so an unplugged drive can't fill the computer's own disk instead.

**A weekly copy on another computer:** share or sync a folder from that computer (a shared network folder, Syncthing, or a cloud folder that computer syncs) and choose it as the second copy. Or once a week tap **Download latest backup** on that computer's browser and keep the file.

**Restoring from a backup:** stop Yusri, put the backup file in the `data` folder named `household.db` (replacing the old one, and remove any `household.db-wal` and `household.db-shm` beside it), then start Yusri again. A file from the second copy folder or a `before-migration-*` file works the same way.

### Moving the whole household

1. Under **More → Settings → Data and backup → Take your home elsewhere**, an admin taps **Make the moving backup**. It downloads
   one file with everything.
2. On the new computer, [install Yusri](#install-yusri) and start it (with the start script or Docker).
3. On its first page, tap **Start from a backup** and choose that file. A backup made on the family's iPhones works
   too. If it was locked with a password there (a `.yusribox` file), Yusri asks for the password; without it nobody can
   open the file. Such a file can't be put into the `data` folder by hand. This works only while the new home is still
   empty, so nothing typed there is lost. An older backup is brought up to the new version by itself. The country, the
   main and second language and the money come back exactly as they were, and stay fixed: to use other ones, start a
   new home. The same goes for a home that started on the phone app and moves to the computer, and the other way round.
4. Everything is back, because the backup is the whole database: stock, products and names, receipts and spending, the shopping list, calendar and tasks, routines and their ticks, the children's lists, bin collection dates and their reminders, people and all settings shared by the family.

One backup is enough: nothing needs to be saved page by page. What isn't in it:

- **Each device's own choices:** who is signed in and the photo screensaver are kept on each phone or browser. Set them again there once. Language, look, menu bar and Home cards belong to each person and come along.
- **The new address:** the new computer shows its own address when it starts. Open that on the phones.
- **The AI model:** the start script downloads it again on the new computer, about 3 GB.
- **Receipt photos kept for training** (only if an admin switched that on, see [Training data](#training-data-optional)):
  no backup ever holds them. Copy the `training` folder from Yusri's data folder into the new computer's data folder
  yourself; **More → Settings → Data and backup → ⓘ** shows where it is, and the moving card reminds you when there are some.
  The ✓ and ✗ marks are in the database, so they move with the backup.

**Never two live copies:** after the moving backup (also one made long ago, before an update), the old computer says "The family moved" each time Yusri opens
there, and it can only be read: every change is refused. A lost phone can still be signed out there, and a PIN changed. Only an admin is offered **Keep using this one**, with a
warning that from then on the two copies drift apart; use it only if the move went wrong. To check the move, compare the counts (people, products,
receipts, tasks, routine ticks, children's lines, bin dates) of the backup and the new computer:
`.venv/bin/python proof/compare_db.py <backup>.db http://<new computer>:8080`. Each line should say `same`.

Moving by hand still works: put the backup in the new computer's `data` folder, named `household.db`, before its first
start.

The `backups` folder only holds older copies (move it too if you want them), and `exports` is written again on start, so neither needs moving.

If you only have a routines file, use **Restore a routines file** instead.

## If something goes wrong

| Problem | Try |
|---|---|
| The phone can't open the page | Check it's on the same Wi-Fi, and that Yusri is running on the computer. Allow incoming connections if it asks. On Windows, choose private networks. On Linux, a firewall may need port 8080 opened |
| The page only shows `unknown_host` | Yusri answers only home addresses, so another website can't reach it through a name it owns. Open the address marked **On phones and tablets** (numbers), `localhost` on the computer itself, the computer's name, or a name ending in `.local`. To use another name, such as one your router gives (`laptop.fritz.box`), start Yusri with `HOUSEHOLD_HOSTS=laptop.fritz.box ./start.sh` (on Windows, `set HOUSEHOLD_HOSTS=laptop.fritz.box` first, then `start.bat`); separate several names with commas, and `*.fritz.box` allows every name ending that way |
| "AI model is off" pops up when you tap Capture, Upload or another button that reads with the AI, or ask Yusri something that needs it (your words stay in the box) | Open the Ollama app, or run the start script again. Everything else keeps working, questions about Yusri itself too |
| The start script says something is missing | Install what it names, open a new window, and run it again |
| Lines are missing | Take a sharper, flatter photo, or add them by hand |
| The camera doesn't open | On an iPhone, open **Settings**, find your browser (such as **Safari**), and turn on **Camera**. On Android, open **Settings → Apps**, choose your browser, then **Permissions → Camera**. Or tap **Photo** to use a saved photo. On a phone over plain HTTP there's no live picture: your camera app opens and takes one photo. Live scanning works on the computer running Yusri, at `localhost:8080`, and on phones over [HTTPS](#https-optional) |
| "No barcode found" | Get closer, use more light, or type the number |

Deleting a child completely also removes their rewards, redeemed rewards and earned award history, including old awards on a reassigned routine. The confirmation counts rewards and redemptions. Earlier backups keep their copies.

Children see no price estimates in stock or shopping and cannot change earlier addition records. Their controls follow the allowed level.


## Photo screensaver

As an admin, open **More → Settings → Photo screensaver**. **Upload photos** selects several pictures from your phone or computer; **New album** creates an album. Photos stay on your Yusri server and never go to AI training.

Choose an album above the grid; **Album ⋯** renames or deletes it while retaining its photos. Select photos to reveal **Add selected to album**, **More ⋯** and **Clear selection**. More shows/hides photos in playback, removes them from the chosen album or deletes them after confirmation. **Delete all photos** is directly in the toolbar and requires confirmation.

**Filter** sorts by name, newest or manual order. **Reorder** reveals drag handles plus **Move up/down** for phones and keyboard users; **Finish ordering** hides these controls.

Expand **Playback settings and preview** to enable this device, set timing, choose albums and shuffle, or start Preview. Automatic playback starts on an adult's idle calendar. Touch or a key returns to the app. Your device controls screen sleep. Photos are included in backups; older backups can retain deleted photos. **Storage and privacy** explains limits and details.


## Closing popups

Click or tap anywhere outside a popup to close it on a computer, tablet or phone. Escape and Cancel also work. If you typed or changed something, Yusri first asks whether to leave without saving: **Keep editing** or **Discard**. The same goes for the back arrow, the menu and the browser's back button on a page with a form. An unconfirmed action is cancelled, and a deletion is never confirmed that way. If a page can't be loaded, it says why and offers **Try again**. Already saved settings or submitted actions are not undone. The outside tap closes the popup first; tap again to use a tab or control underneath.

On desktop, select the arrow at the bottom of the sidebar to switch between labeled pages and icons. The sidebar remembers your choice on this device.

In Calendar, Week and Month have a full-screen button beside the view selector. Tap an entry to open it. On phones, Add is beside the account icons.
