Build \& Run Guide — pylaghu (py-ide-light)



This document explains how to run pylaghu from source or build a standalone executable on Windows, macOS, or Linux.



1\. Prerequisites



Before getting started, ensure the following tools are installed:



Python 3.10+ — Installed and available on your PATH.

Git — Required to clone the repository.

Linux: Tkinter Support



Linux users must ensure that Tk support is installed for tkinter.



Install it using the appropriate package manager:



Debian / Ubuntu

bash

sudo apt update \&\& sudo apt install python3-tk



Fedora

bash

sudo dnf install python3-tkinter



Arch Linux

bash

sudo pacman -S tk



Note: No third-party runtime packages are required. All runtime dependencies come from the Python standard library.

2\. Clone the Repository



Clone the repository and navigate to the project directory:



bash

git clone https://github.com/dghorai/py-ide-light.git

cd py-ide-light



Verify the Project Structure



Before proceeding, verify that the project has the following structure:



text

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



3\. Set Up a Virtual Environment



Create and activate a clean virtual environment inside the project root.



Windows (Command Prompt)

cmd

python -m venv .venv

.venv\\Scripts\\activate



Windows (PowerShell)

powershell

python -m venv .venv

.\\.venv\\Scripts\\Activate.ps1



macOS / Linux

bash

python3 -m venv .venv

source .venv/bin/activate





Once activated, your terminal should indicate that the virtual environment is active.



4\. Build a Standalone Executable



Building produces a native executable for the operating system on which you run the build:



Windows: pylaghu.exe

macOS / Linux: pylaghu

Step 1: Install PyInstaller



Install PyInstaller in your active virtual environment:



bash

pip install pyinstaller



Step 2: Run the Build Script



Execute the build script from the project root:



bash

python build.py



Step 3: Locate the Output Binary



After a successful build, the executable will be available in the dist/ directory:



Operating System	Output Path

Windows	dist\\pylaghu.exe

macOS / Linux	dist/pylaghu

5\. Verify \& Share the Build

Step 1: Test the Executable



Run the executable from a terminal first so that any startup errors remain visible.



Windows:



powershell

.\\dist\\pylaghu.exe





macOS / Linux:



bash

./dist/pylaghu



Step 2: Set Executable Permissions (macOS / Linux)



If you copy the binary to another machine, ensure that it retains executable permissions.



You can restore them using:



bash

chmod +x dist/pylaghu



Step 3: Perform Clean Rebuilds



The build.py script automatically passes the following PyInstaller options:



\--clean — Cleans temporary build files and caches.

\--noconfirm — Overwrites existing build outputs without prompting.



This ensures that previous build/ and dist/ outputs are cleaned and replaced during subsequent builds.



Build complete! Your standalone pylaghu executable is now ready to test and distribute.

