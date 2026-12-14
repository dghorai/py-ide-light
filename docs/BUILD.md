\# Build \& Run Guide — `pylaghu` (`py-ide-light`)



This document explains how to run `pylaghu` from source or build a standalone executable on \*\*Windows\*\*, \*\*macOS\*\*, or \*\*Linux\*\*.



\## 1. Prerequisites



\- \*\*Python 3.10+\*\* installed and available on your `PATH`.

\- \*\*Git\*\* to clone the repository.

\- \*\*Linux users only:\*\* Ensure Tk support is installed for `tkinter`.

&#x20; - \*\*Debian / Ubuntu:\*\* `sudo apt update \&\& sudo apt install python3-tk`

&#x20; - \*\*Fedora:\*\* `sudo dnf install python3-tkinter`

&#x20; - \*\*Arch:\*\* `sudo pacman -S tk`

\- \*\*No third-party runtime packages are required.\*\* All runtime dependencies come from the Python standard library.



\## 2. Clone the Repository



```bash

git clone \[https://github.com/dghorai/py-ide-light.git](https://github.com/dghorai/py-ide-light.git)

cd py-ide-light

```



Verify the project structure before proceeding:



```text

py-ide-light/

├── docs/

├── pylaghu/

│   ├── \_\_init\_\_.py

│   └── gui.py

├── app.py

├── build.py

├── pylaghuw.bat

├── LICENSE

└── README.md

```



\## 3. Set Up a Virtual Environment



Create and activate a clean virtual environment inside the project root.



\### Windows (Command Prompt)



```bash

python -m venv .venv

.venv\\Scripts\\activate

```



\### Windows (PowerShell)



```bash

python -m venv .venv

.\\.venv\\Scripts\\Activate.ps1

```



\### macOS / Linux



```bash

python3 -m venv .venv

source .venv/bin/activate

```



\## 4. Build a Standalone Executable



Building produces a native executable for the operating system you run the build on (`.exe` on Windows, native binary on macOS/Linux).



1\. Install PyInstaller in your active virtual environment:



&#x20;  ```bash

&#x20;  pip install pyinstaller

&#x20;  ```



2\. Run the build script:



&#x20;  ```bash

&#x20;  python build.py

&#x20;  ```



3\. Locate the output binary:

&#x20;  - \*\*Windows:\*\* `dist\\pylaghu.exe`

&#x20;  - \*\*macOS / Linux:\*\* `dist/pylaghu`



\## 5. Verify \& Share the Build



1\. Test from a terminal first so any startup errors remain visible:

&#x20;  - \*\*Windows:\*\* `.\\dist\\pylaghu.exe`

&#x20;  - \*\*macOS / Linux:\*\* `./dist/pylaghu`



2\. \*\*Permissions on macOS / Linux:\*\* If copying the binary to another machine, ensure it remains executable:



&#x20;  ```bash

&#x20;  chmod +x dist/pylaghu

&#x20;  ```



3\. \*\*Clean rebuilds:\*\* `build.py` automatically passes `--clean --noconfirm`, overwriting previous `build/` and `dist/` outputs cleanly.

