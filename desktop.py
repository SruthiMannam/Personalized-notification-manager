"""Optional macOS desktop window. Install pywebview, then run python desktop.py."""
import threading, time, webbrowser
import uvicorn
def serve():
    uvicorn.run("app:app",host="127.0.0.1",port=8000,log_level="warning")
if __name__=="__main__":
    threading.Thread(target=serve,daemon=True).start()
    time.sleep(1.5)
    try:
        import webview
        webview.create_window("Notification Manager","http://127.0.0.1:8000",width=1120,height=820)
        webview.start()
    except ImportError:
        print("pywebview is not installed. Open http://127.0.0.1:8000 in your browser.")
        webbrowser.open("http://127.0.0.1:8000")
        while True: time.sleep(1)
