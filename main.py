from fastapi import FastAPI, Request
import uvicorn

app = FastAPI()

@app.post("/email/webhook")
async def email_webhook(req: Request):
    data = await req.json()
    print("--- NEW INBOUND EMAIL RECEIVED ---")
    print("From:", data.get('data', {}).get('from'))
    print("Subject:", data.get('data', {}).get('subject'))
    # This will log the entire payload to your VS Code terminal
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
