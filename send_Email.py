import requests

# Replace with your actual key from the Resend Dashboard
RESEND_API_KEY = "your_key_here"

url = "https://resend.com"
headers = {
    "Authorization": f"Bearer {RESEND_API_KEY}",
    "Content-Type": "application/json"
}
data = {
    "from": "onboarding@resend.dev",
    "to": ["your_email@gmail.com"], # Use your real email here
    "subject": "Test Webhook Flow",
    "html": "<p>Reply to this email to test the webhook!</p>"
}

response = requests.post(url, headers=headers, json=data)
print("Send status:", response.json())
