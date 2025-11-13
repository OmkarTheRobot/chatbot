import vosk # type: ignore
import pyaudio # type: ignore
import json
import pyttsx3 # type: ignore
import os
import re
from difflib import get_close_matches
import time
import multiprocessing
# --- 1. CONFIGURATION AND DATA ---

# IMPORTANT: Make sure this path points to the Vosk model folder you downloaded.
# It should be in the same directory as this script.
MODEL_PATH = "vosk-model-small-en-us-0.15"

# Initialize Text-to-Speech Engine
try:
    tts_engine = pyttsx3.init()
    # Set a slower speaking rate for clarity
    current_rate = tts_engine.getProperty('rate')
    tts_engine.setProperty('rate', current_rate - 50)
    print("TTS Engine initialized successfully.")
except Exception as e:
    # If pyttsx3 initialization fails, we can still run the recognition part.
    print(f"Error initializing pyttsx3: {e}. Speech output will be disabled.")
    tts_engine = None

# Offline Knowledge Base extracted from your DATASET files
# The keys are question patterns (simplified for matching) and the values are the answers.
# Enhancement: Added M2 and M3 missions and full PEOs/PSOs from the data.
KNOWLEDGE_BASE = {
    # ------------------ FOUNDER AND DEPARTMENT DETAILS ------------------
    "who founded lili": "The project 'LILI' was founded by a team consisting of Suyash Varekar, Dharmchand Chandanshive, Ritesh Chavhan, Vaibhav Buddhe, and Devraj Mane.",
    "what is the department program": "The department offers a B.Tech program in Artificial Intelligence and Machine Learning, which is a four-year course with an intake of 60 students. It was established in 2022.",
    "what are the key highlights": "Key highlights include that AIML is a versatile, future-oriented discipline with excellent career scope, high salary packages, and entrepreneurship opportunities. The department has experienced and dynamic faculty and modern laboratories with open-source software and GPU/CPU systems.",
    "what are the job roles": "Graduates can work in roles such as Software Engineer, Data Scientist, Data Analyst, NLP Engineer, Robotics Engineer, Big Data Engineer, Research Scientist, and UI/UX designer.",
    
    # ------------------ VISION, MISSION, AND OBJECTIVES ------------------
    "what is the vision": "The vision of the program is to develop competent professionals in AI and ML, contributing globally to the benefit of industry and society.",
    "what is mission m1": "Mission M1 is to develop state-of-the-art academic and infrastructural facilities to produce self-sustainable professionals.",
    "what is mission m2": "Mission M2 is to collaborate with Industry through project-based learning and internships to enable students to explore and apply various learning directions.",
    "what is mission m3": "Mission M3 is to equip students with interdisciplinary skill sets to build intelligent systems, which in turn provides dynamic and promising careers in the global marketplace.",
    "what is peo one": "Program Educational Objective 1 is to provide graduates with the proficiency to utilize fundamental knowledge of Computer Science, Mathematics, AI, and ML to provide industry-accepted solutions.",
    "what is peo two": "Program Educational Objective 2 is to enable students to exercise problem-solving capacity with effective use of analysis, design, and development that address idea realization.",
    "what is peo three": "Program Educational Objective 3 is to demonstrate effective communication, engage in teamwork, exhibit leadership skills and ethical attitude, and achieve professional advancement through continuing education.",
    "what is pso one": "Program Specific Outcome 1 is that graduates should be able to apply AI-based skills for effective decision-making in several domains such as business and governance domains.",
    "what is pso two": "Program Specific Outcome 2 is that graduates should be able to use tools and techniques in Artificial Intelligence and Machine Learning for solving multidisciplinary problems.",
    
    # ------------------ HOD AND FACULTY DETAILS ------------------
    "who is the hod": "The Head of the Department is Dr. Siddheshwar Vilas Patil. He is an Associate Professor with qualifications including Ph.D. in CSE, M.Tech in CSE, and BE in IT.",
    "what is the hods email": "The official HOD email is hodai.dypcet@dypgroup.edu.in.",
    "who are the faculty members": "The key faculty members include Dr. Siddheshwar Vilas Patil, Dr. Keerti S. Mahajan, Mrs. Shamal C. Desai, Mrs. Pallavi S. Gholap, Dr. Pravin Bhimrao Desai, Dr. Tanvi Rahul Patil, Ms. Aafrin Akil Khan, and Dr. Sachin Balawant Takmar.",
    "what is dr keerti mahajans specialization": "Dr. Keerti S. Mahajan's specialization is in Web Development, Machine Learning, and Deep Learning.",
    "what is dr sachin takmars specialization": "Dr. Sachin Balawant Takmar specializes in AI, Machine Learning, Deep Learning, NLP, and Generative AI.",
    "what is dr pravin desai specialization": "Dr. Pravin Bhimrao Desai specializes in Embedded Systems, Microcontrollers, IoT, Signal Processing, Image Processing, Machine Learning, and Deep Learning.",

    # ------------------ LABS AND ACHIEVEMENTS ------------------
    "tell me about the ai lab": "The Artificial Intelligence Lab (Lab-3) provides an environment for implementing AI techniques. It features 13th Gen Intel i7 processors and tools like Python with TensorFlow, Keras, PyTorch, OpenCV, NLTK, MATLAB, Jupyter Notebook, and Prolog.",
    "what are the department achievements": "The department has several achievements, including five students being SIH 2023 Finalists, one student receiving the Best Outstanding Student of 2023-24 award, and one student being awarded the NPTEL Platinum Delight Student badge.",
    "what are the student clubs": "The professional student clubs are the 'AI Dreamers Club,' which focuses on coding ideas, IoT, Python, and robotics; and 'ASPIRE,' the student association that organizes technical events, competitions, and departmental trips.",
    
    # ------------------ ASSISTANT COMMANDS ------------------
    "thank you": "You are welcome! Let me know if you have any other questions.",
    "stop assistant": "Goodbye! The assistant is now shutting down.",
    "exit program": "Goodbye! The assistant is now shutting down.",
    "shut down": "Goodbye! The assistant is now shutting down.",
    "hello": "Hello! I am your offline knowledge assistant. Please ask me a question about the AIML department.",
    "hi": "Hi! How can I help you today?",
    "what can you do": "I can answer questions based on the AIML department's data, such as faculty details, program highlights, lab information, and department vision.",
}

# --- TTS Worker Function (must be global for Windows multiprocessing) ---
def tts_worker(text):
    """Runs pyttsx3 in a separate process to avoid audio conflicts."""
    import pyttsx3
    engine = pyttsx3.init(driverName='sapi5')
    engine.setProperty('rate', 165)
    engine.setProperty('volume', 1.0)
    engine.say(text)
    engine.runAndWait()
    engine.stop()
# --- 2. CORE UTILITY FUNCTIONS ---

def speak(text, stream=None):
    """Speak text in a separate process so PyAudio and SAPI don't conflict."""
    print(f"\nAssistant: {text}")

    # Stop mic stream if active
    if stream:
        try:
            if stream.is_active():
                stream.stop_stream()
        except Exception:
            pass

    # Start TTS in a separate process
    process = multiprocessing.Process(target=tts_worker, args=(text,))
    process.start()
    process.join()  # Wait for it to finish before resuming mic

    # Restart mic
    if stream:
        try:
            if not stream.is_active():
                stream.start_stream()
        except Exception:
            pass


def clean_transcript(text):
    """Cleans and normalizes the recognized text for pattern matching."""
    text = text.lower()
    text = re.sub(r'[^\w\s]', '', text) # Remove punctuation
    return text.strip()

def find_best_answer(query):
    """
    Finds the best matching answer from the knowledge base using:
    1. Close matching for direct questions (most accurate for VOSK)
    2. Fallback keyword matching for broader queries
    """
    query_words = clean_transcript(query)
    
    # --- Step 1: Check for an exact or close match to specific questions ---
    # Use close match (cutoff 0.75) to handle slight misrecognitions
    best_match = get_close_matches(query_words, KNOWLEDGE_BASE.keys(), n=1, cutoff=0.75)
    
    if best_match:
        key = best_match[0]
        return KNOWLEDGE_BASE[key]
    
    # --- Step 2: Fallback to keyword matching for common entities ---
    
    # HOD/Head
    if any(keyword in query_words for keyword in ["hod", "head of department", "head"]):
        return KNOWLEDGE_BASE.get("who is the hod", "The HOD is Dr. Siddheshwar Vilas Patil. Do you need his email?")
        
    # Faculty/Professors
    if any(keyword in query_words for keyword in ["faculty", "professors", "teachers"]):
        return KNOWLEDGE_BASE.get("who are the faculty members", "The department has several experienced faculty members. Do you want to know their specializations?")
        
    # Labs/Facilities
    if any(keyword in query_words for keyword in ["lab", "laboratory", "ai lab", "machine learning lab"]):
        return KNOWLEDGE_BASE.get("tell me about the ai lab", "The AI Lab features i7 processors and tools like PyTorch and TensorFlow.")
        
    # Program/Course
    if any(keyword in query_words for keyword in ["program", "course", "btech"]):
        return KNOWLEDGE_BASE.get("what is the department program", "The department offers a four-year B.Tech in Artificial Intelligence and Machine Learning.")

    # Specializations/Research
    if "specialization" in query_words:
        if "keerti" in query_words or "mahajan" in query_words:
             return KNOWLEDGE_BASE.get("what is dr keerti mahajans specialization", "Dr. Keerti Mahajan specializes in Web Development, Machine Learning, and Deep Learning.")
        elif "sachin" in query_words or "takmar" in query_words:
             return KNOWLEDGE_BASE.get("what is dr sachin takmars specialization", "Dr. Sachin Takmar specializes in AI, Machine Learning, Deep Learning, NLP, and Generative AI.")
        elif "pravin" in query_words or "desai" in query_words:
            return KNOWLEDGE_BASE.get("what is dr pravin desai specialization", "Dr. Pravin Desai specializes in IoT, Embedded Systems, and Machine Learning.")
        else:
            return "Could you specify which faculty member's specialization you are interested in?"

    return "I'm sorry, I could not find a specific answer for that question in my current knowledge base. Could you please rephrase it, or ask about the faculty, labs, vision, or highlights?"


# --- 3. MAIN ASSISTANT LOGIC ---

def run_assistant():
    """Main function to initialize and run the voice assistant."""
    if not os.path.exists(MODEL_PATH):
        speak(f"Error: The Vosk model folder was not found at {MODEL_PATH}. Please download it and place it in the script directory.")
        return

    # Initialize Vosk model and recognizer
    try:
        model = vosk.Model(MODEL_PATH)
        recognizer = vosk.KaldiRecognizer(model, 16000)
    except Exception as e:
        speak(f"Error loading Vosk model or recognizer: {e}")
        return

    # Initialize PyAudio
    p = pyaudio.PyAudio()
    stream = p.open(format=pyaudio.paInt16,
                    channels=1,
                    rate=16000,
                    input=True,
                    frames_per_buffer=8000)

    speak("Assistant is ready. Please say 'Hello' to start, or 'Stop assistant' to exit.", stream)

    while True:
        try:
            # Ensure stream is valid before reading
            if stream is None or not stream.is_active():
                # Reinitialize mic stream if it's lost
                print("🔁 Reinitializing mic stream...")
                stream = p.open(format=pyaudio.paInt16,
                                channels=1,
                                rate=16000,
                                input=True,
                                frames_per_buffer=8000)
                time.sleep(0.3)

            # Read audio safely
            data = stream.read(4000, exception_on_overflow=False)
            if len(data) == 0:
                continue

            # Process recognition
            if recognizer.AcceptWaveform(data):
                result = json.loads(recognizer.Result())
                transcript = result.get('text', '').lower().strip()
                if not transcript:
                    continue

                print(f"\nUser: {transcript}")

                # Exit commands
                if any(cmd in transcript for cmd in ["stop assistant", "exit program", "shut down"]):
                    response = KNOWLEDGE_BASE.get("stop assistant")
                    speak(response, stream)
                    break

                # Find and speak answer
                response = find_best_answer(transcript)
                speak(response, stream)

        except KeyboardInterrupt:
            speak("Program interrupted. Shutting down.", stream)
            break

        except Exception as e:
            print(f"⚠️ An error occurred during runtime: {e}")
            # Try to safely restart the mic if needed
            try:
                if stream is not None:
                    stream.stop_stream()
                    stream.close()
                stream = p.open(format=pyaudio.paInt16,
                                channels=1,
                                rate=16000,
                                input=True,
                                frames_per_buffer=8000)
                time.sleep(0.5)
                print("🎤 Mic stream recovered.")
            except Exception as e2:
                print(f"❌ Failed to recover stream: {e2}")
                break

    # Clean up resources
    try:
        if stream is not None:
            stream.stop_stream()
            stream.close()
    except Exception:
        pass
    p.terminate()


if __name__ == "__main__":
    run_assistant()