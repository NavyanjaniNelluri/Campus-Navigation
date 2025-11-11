from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from dotenv import load_dotenv
import os, json, re, requests

from langchain_google_genai import ChatGoogleGenerativeAI

# Load API key
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# ✅ Initialize FastAPI first
app = FastAPI()

# Serve frontend
@app.get("/")
async def serve_home():
    return FileResponse("index.html")

# LangChain LLM setup
llm = ChatGoogleGenerativeAI(model="gemini-1.5-flash", google_api_key=GEMINI_API_KEY)

# Intent detection function
def detect_intent(query: str):
    query_lower = query.lower()
    if "direction" in query_lower or "route" in query_lower or "how to reach" in query_lower:
        return "directions"
    elif "event" in query_lower or "fest" in query_lower or "calendar" in query_lower:
        return "events"
    else:
        return "campus_info"

# ✅ Define /chat route AFTER app is initialized
@app.post("/chat")
async def chat(request: Request):
    data = await request.json()
    query = data.get("query", "")

    intent = detect_intent(query)

    # Handle directions
    if intent == "directions":
        match = re.search(r"from (.+) to (.+)", query.lower())
        if match:
            origin, destination = match.groups()
            api_key = os.getenv("GOOGLE_MAPS_API_KEY")
            url = f"https://maps.googleapis.com/maps/api/directions/json?origin={origin}&destination={destination}&key={api_key}"
            response = requests.get(url).json()

            if response["status"] == "OK":
                steps = [s["html_instructions"] for s in response["routes"][0]["legs"][0]["steps"]]
                return JSONResponse({"response": "Here are the directions:", "steps": steps})
            else:
                return JSONResponse({"response": f"Error: {response['status']}"})

        return JSONResponse({"response": "Please ask like: 'How do I get from Library to Cafeteria?'"})

    # Handle events
    elif intent == "events":
        with open("campus_data.json", "r") as f:
            campus_data = json.load(f)
        events = campus_data.get("events", {})
        event_list = [f"{k}: {v}" for k, v in events.items()]
        return JSONResponse({"response": "Here are the upcoming events:", "events": event_list})

    # Handle campus info (Gemini + JSON)
    else:
        with open("campus_data.json", "r") as f:
            campus_data = json.load(f)
        docs = [f"{k}: {v}" for k, v in campus_data["locations"].items()]
        context = "\n".join(docs)

        prompt = f"""
        You are a helpful campus guide.
        Context: {context}
        Question: {query}
        Answer clearly.
        """
        response = llm.invoke(prompt)
        return JSONResponse({"response": response.content})
