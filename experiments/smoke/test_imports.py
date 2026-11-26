import traceback
try:
    from robot_assistant.voice.main import VoiceListener
    print("VoiceListener imported successfully")
except Exception as e:
    print("Error importing VoiceListener:")
    traceback.print_exc()

try:
    from robot_assistant.voice.tts.engine import TextToSpeech
    print("TextToSpeech imported successfully")
except Exception as e:
    print("Error importing TextToSpeech:")
    traceback.print_exc()
