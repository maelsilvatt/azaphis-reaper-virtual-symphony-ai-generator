# Azaphis Reaper Virtual Symphony AI Generator

![Engine](https://img.shields.io/badge/Engine-Azaphis_Reaper-orange?style=for-the-badge)
![Architecture](https://img.shields.io/badge/Architecture-Hexagonal-blue?style=for-the-badge)
![Worker Pattern](https://img.shields.io/badge/Worker_Pattern-Pipes_&_Filters-purple?style=for-the-badge)
![Frontend](https://img.shields.io/badge/Frontend-Stein_Chords_SPA-emerald?style=for-the-badge)

Azaphis Reaper VS AI Generator is an advanced orchestration engine designed to automate the extraction, processing, and generation of musical assets. It intercepts standard chord links, scrapes metadata, cleans structural text, generates printable PDF chord sheets, parses setlists, and enqueues backing track (VS) generation requests.

---

## 🏗️ Core Architecture (Hexagonal)

The application core strictly follows **Hexagonal Architecture (Ports and Adapters)**. The business logic is isolated from database technologies, scraping frameworks, and external APIs.

### 1. Core Component Breakdown
* **Domain Layer:** Pure Python entities (`Song`, `Chord`, `Audio`) containing data structures and business constraints with zero external dependencies.
* **Inbound Adapters (Driving):** Telegram Bot handlers that catch user commands (`/setlist`, URL processing requests) and pass them down to the use cases.
* **Application Core (Use Cases):**
  * `ProcessSongUseCase`: Coordinates foundational scraping, in-memory PDF generation, text chord extraction, reference audio downloading, and catalog persistence.
  * `ProcessSetlistUseCase`: Parses unstructured text blocks, automatically computes upcoming event dates using regex, shifts musical categories (Pop, Rock, Acoustic), and executes fuzzy string matching against the database.
* **Ports & Outbound Adapters (Driven):** Structural interfaces implemented by concrete infrastructure services (Playwright for web scraping, Turso for SQLite storage, Redis for queuing, and custom engines for PDF/Audio management).

### 🖥️ Application Screenshots

#### Catalog Overview
<p align="center">
  <img src="./images/stein-chords-main-page.png" width="750" alt="Main Catalog">
</p>

#### Dynamic Chord Player
<p align="center">
  <img src="./images/stein-chords-chord-page.png" width="750" alt="Chord View">
</p>

### System Architecture Diagram

```mermaid
graph TD
    subgraph InboundAdapters [Primary / Driving Adapters]
        TG[Telegram Bot]
        HC[Health Check HTTP API]
    end

    subgraph HexagonalCore [Hexagonal Application Core]
        direction TB
        SUC[Process Song Use Case]
        LUC[Process Setlist Use Case]
    end

    subgraph OutboundPorts [Driven Ports / Interfaces]
        direction LR
        P1[ChordScraperPort]
        P2[MusicRepositoryPort]
        P3[JobQueuePort]
        P4[AudioDownloaderPort]
        P5[PdfGeneratorPort]
        P6[ChordExtractorPort]
    end

    subgraph OutboundAdapters [Secondary / Driven Adapters]
        PL[Playwright SPA Scraper]
        DB[(Turso SQLite)]
        RQ[Redis Task Queue]
        DL[yt-dlp Engine]
        PDF[WeasyPrint/PDF Generator]
        EXT[PDF Text Extractor]
    end

    %% Driving Connections
    TG -->|Triggers| SUC
    TG -->|Triggers| LUC
    HC -->|Pings| SUC

    %% Core Dependency on Ports
    SUC --> P1
    SUC --> P2
    SUC --> P3
    SUC --> P4
    SUC --> P5
    SUC --> P6
    
    LUC --> P2

    %% Ports Implementation by Adapters
    P1 -.-> PL
    P2 -.-> DB
    P3 -.-> RQ
    P4 -.-> DL
    P5 -.-> PDF
    P6 -.-> EXT

```

---

## Azaphis Virtual Symphony (VS) Background Worker

While the Core Application is Hexagonal, the asynchronous background worker (`pipeline_service`) implements a **Pipes and Filters** processing style. Once a task payload is dequeued from Redis, the audio asset and its extracted text flow through a strict pipeline of transformations and ML inference.

### 📂 Generated Output Artifact

Below is the visual result of the structured and automated project, prepared directly for Reaper and ready for mixdown:

<p align="center">
  <img src="./images/reaper-vs-generated.png" width="800" alt="Automated Reaper Project Output">
</p>

### Internal Pipes & Filters Sequence

```mermaid
graph LR
    subgraph WorkerPipeline [pipeline_service Execution Pipeline]
        direction LR
        Deq[Dequeue Payload] --> TGDl[Telegram Download]
        TGDl --> Demucs[Demucs: Stem Separation]
        Demucs --> Librosa[Librosa: Click Generation]
        Librosa --> Llama[Llama 3.1: Chord Structurer]
        Llama --> Guide[Cue Gen: Guide Track Synth]
        Guide --> Reaper[Reaper Gen: .RPP Scaffold]
        Reaper --> Backup[Storage: Local Backup]
        Backup --> Pack[Storage: Compress .7z]
        Pack --> TGUp[Telegram Upload]
    end

```

### Complete Worker Lifecycle Workflow

```mermaid
sequenceDiagram
    participant User as Telegram User
    participant Q as Message Broker (Redis)
    participant Worker as pipeline_service
    participant API as Telegram API
    participant Demucs as Demucs GPU Engine
    participant Audio as Librosa (Audio Eng.)
    participant LLM as Llama 3.1 (Inference)
    participant FileSys as File System

    User->>Q: Request VS Generation (via Core)
    Q->>Worker: Dequeue Task Payload
    
    Worker->>API: send_status_message ("Worker triggered")
    
    activate Worker
    Note over Worker: --- START TRY BLOCK ---
    Worker->>API: download_telegram_audio (.m4a)
    API-->>Worker: Save temp file
    
    Worker->>Demucs: separate_audio_stems()
    Note right of Demucs: Isolates Vocals, Bass, Drums, Keys via GPU
    Demucs-->>Worker: Return stems_folder
    
    Worker->>Audio: generate_click_track()
    Note right of Audio: Transient analysis & click track synthesis
    Audio-->>Worker: Return detected_bpm
    
    Worker->>LLM: structure_chord_with_llm()
    Note right of LLM: Maps raw chord chart to strict JSON schema
    LLM-->>Worker: Return structured_chord_json
    
    Worker->>Worker: generate_consolidated_guide_track()<br/>(Synthesizes vocal count-ins into timeline)
    
    Worker->>FileSys: organize_stems_structure()
    Worker->>FileSys: generate_reaper_project() (.RPP Scaffold)
    Worker->>FileSys: save_local_backup()
    Worker->>FileSys: compress_and_chunk_7z() (Split <50MB)
    
    Worker->>API: send_chunked_documents() (Upload assets)
    Note over Worker: --- END TRY BLOCK ---
    
    deactivate Worker
    
    Note over Worker, FileSys: --- FINALLY BLOCK (Guaranteed Cleanup) ---
    Worker->>API: delete_message() (Removes status message)
    Worker->>FileSys: cleanup_temporary_files() (Purge ephemeral artifacts)
    
    API-->>User: Files Delivered

```

---

## 🎸 Stein Chords Frontend (Mock UI)

The **Stein Chords SPA** is the decoupled React frontend for the Azaphis ecosystem.

### Purpose

It serves as an interactive mock and display layer. Instead of reading plain text files, users and the automated Playwright scraper interact with this reactive UI. It renders beautifully formatted chords alongside synchronized background video playback (powered by the Lyria 3 Engine).

The scraper relies on this frontend to dynamically render the data before capturing it, ensuring the final generated PDFs are styled perfectly.

### How to Access the Mock

If you are running the system locally via Docker, the frontend is exposed on port `8080`.

You can access the catalog directly or utilize **deep linking** to jump straight into a mocked song view (which is what the Telegram bot triggers):

* **Catalog View:** `http://localhost:8080/`
* **Direct Song Access (Deep Link):** `http://localhost:8080/?song=ocean-breeze`

> **Note:** When the Python backend scrapes the site via Docker, it automatically translates `localhost:8080` to the internal container DNS `stein-chords-frontend:8080` to prevent network loopback issues.

---

## 🚀 Getting Started

### Prerequisites

* Python 3.12+
* Node.js & npm (for the Stein Chords frontend)
* Docker & Docker Compose
* Telegram Bot Token (BotFather)
* Turso Database Token
* **Ollama Runtime** (com o modelo `llama3.1` instalado)

### Environment Variables (`.env`)

```env
BOT_TOKEN=your_telegram_bot_token
CHAT_ID=your_target_group_chat_id
TURSO_URL=libsql://your-db-url.turso.io
TURSO_TOKEN=your_turso_auth_token
REDIS_URL=redis://localhost:6379
SUPPORTED_DOMAINS=localhost,yourdomain.com

```

### Running the Application

1. **Start the Infrastructure (Redis, Frontend):**

```bash
docker-compose up -d

```

2. **Install Python Dependencies:**

```bash
pip install -r requirements.txt
playwright install chromium

```

3. **Download and Initialize the Local LLM (Ollama):**
Certify that Ollama is serving and download Llama 3.1 (8B):

```bash
ollama pull llama3.1

```

4. **Run the Azaphis Core:**

```bash
python main.py

```

### Usage (Telegram Commands)

<p align="center">
  <img src="./images/telegram-chatbot-message.png" width="300" alt="Telegram Chatbot Interaction">
</p>

* **Process a Song:** Send a link to the bot with a channel flag.
`http://localhost:8080/?song=golden-hour --channel pop`
* **Generate Only Backing Track (VS):**
`http://localhost:8080/?song=golden-hour --vs`
* **Generate a Setlist:**
`/setlist Sunday Group A: Golden Hour, Ocean Breeze`


## 📚 References & Documentation

For more detailed information regarding the core technologies, engines, and models used in this project, please refer to their official documentation:

* **[Ollama](https://ollama.com/)** - Local LLM execution and inference (Llama 3.1).
* **[Demucs (Facebook Research)](https://github.com/facebookresearch/demucs)** - Deep learning models for music source separation.
* **[Librosa](https://librosa.org/)** - Python library for audio and music analysis (Click track generation).
* **[Playwright](https://playwright.dev/)** - Framework for Web Testing and Scraping.
* **[Turso](https://turso.tech/)** - Edge-hosted SQLite database (libSQL).
* **[yt-dlp](https://github.com/yt-dlp/yt-dlp)** - Command-line audio/video downloader.

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.