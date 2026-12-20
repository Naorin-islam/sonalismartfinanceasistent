@echo off
if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
)
echo Starting Sonali Bank AI Chatbot at http://localhost:8501 ...
streamlit run app.py
pause
