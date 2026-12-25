import os
from dotenv import load_dotenv
from sarvamai import SarvamAI
from sarvamai.play import save

load_dotenv()
client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])

# 1. Bulbul: text -> speech
audio = client.text_to_speech.convert(
    text="Aaj Swiggy pe 340 rupaye kharch kiye aur do ghante padhai ki.",
    language_code="hi-IN",
    model="bulbul:v4-flash",
    speaker="simran_en_customer",
)
save(audio, "test.wav")
print("1. Bulbul: saved test.wav")

# 2. Saaras: speech -> text
result = client.speech_to_text.transcribe(
    file=open("test.wav", "rb"),
    model="saaras:v4",
    mode="transcribe",
)
print("2. Saaras heard:", result.transcript)

# 3. Sarvam 105B: text -> JSON
response = client.chat.completions_v2(
    model="sarvam-105b",
    messages=[
        {"role": "system", "content": "Extract spends and study hours from the user's text. Reply ONLY with JSON like {\"spends\":[{\"category\":\"\",\"amount\":0}],\"study_hours\":0}"},
        {"role": "user", "content": result.transcript},
    ],
)
print("3. 105B JSON:", response.choices[0].message.content)