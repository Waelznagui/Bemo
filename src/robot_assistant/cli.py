"""Choose a runtime without importing hardware modules until needed."""
import argparse
import runpy

MODES = {
    "robot": "robot_assistant.runtime.robot",
    "laptop": "robot_assistant.runtime.laptop",
    "pi": "robot_assistant.runtime.pi",
    "api": "robot_assistant.api.server",
    "rag": "robot_assistant.rag.main",
}

def main():
    parser = argparse.ArgumentParser(description="Robot Assistant runtime launcher")
    parser.add_argument("mode", choices=MODES, help="api runs the dashboard API; robot/laptop run the full assistant")
    args = parser.parse_args()
    from dotenv import load_dotenv
    from robot_assistant.paths import PROJECT_ROOT
    load_dotenv(PROJECT_ROOT / ".env")
    runpy.run_module(MODES[args.mode], run_name="__main__")

if __name__ == "__main__":
    main()
