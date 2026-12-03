https://beu-result-analyser.streamlit.app/
# 🎓 BEU Insights Master

A premium, high-performance result analyzer for Bihar Engineering University (BEU). 
Built with modern technologies to provide real-time insights, analytics, and AI-powered result assistance.

## ✨ Features

-   **BEU API lookups**: Fetches a bounded range from one selected college sequentially.
-   **CAPTCHA-safe behavior**: Stops when BEU requests verification and directs users to the official result portal.
-   **Manual CSV import**: Analyze result summaries obtained through BEU's official portal without automating CAPTCHA.
-   **🤖 AI Assistant**: Ask questions about results using Google Gemini AI (e.g., "What's my SGPA?", "Who are the toppers?")
-   **📊 Batch Analytics**: Visualize pass/fail rates, SGPA distribution, and more.
-   **🏆 Topper Leaderboard**: Identify the top performers in the imported or fetched data.
-   **📥 Data Export**: Download the current results as CSV for offline use.
-   **🎨 Responsive UI**: A clean, mobile-friendly dashboard interface.

## 🚀 Getting Started

### Prerequisites

Ensure you have Python 3.8+ installed.

### Installation

1.  Navigate to the project directory:
    ```bash
    cd "e:/beu my/beu_result_master"
    ```
2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```

### Running the App

Run the application using Streamlit:
```bash
streamlit run app.py
```

## 🛠️ Configuration

Use the sidebar to select:
-   **Batch Year**: The admission year (e.g., 24 for 2024).
-   **College & Branch**: Select from the comprehensive list of BEU institutions.
-   **Range**: Define a roll-number range (maximum 200 registrations per lookup).

### Advanced Features

#### 🤖 AI Assistant
1. Get a free Gemini API key from: https://makersuite.google.com/app/apikey
2. Enter the API key in the sidebar under "AI Assistant"
3. Go to the "AI Assistant" tab after fetching results
4. Ask questions like:
   - "What's the class average SGPA?"
   - "Who are the top 5 students?"
   - "How many students passed?"
   - "What's my performance compared to the class?"

#### CAPTCHA-safe lookup and CSV import
- If BEU requests CAPTCHA or human verification, the app stops the lookup. It does not solve or bypass the challenge.
- Open the official BEU result portal, complete the verification there, and use BEU's own result page to obtain the information.
- Use the app's **Import results after manual BEU verification** panel to download the CSV template, enter the result summaries you are allowed to handle, and load the CSV for analytics.
- Uploaded CSV files are processed by the Streamlit server. For private class records, run the app locally.

## 📝 Credits

**Designed & Built by Master Developer Kumar Sonu from MIT**

Based on the official BEU Results API.
