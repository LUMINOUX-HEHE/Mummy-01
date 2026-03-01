import sys
import os

# Add the mummy directory to the path
sys.path.insert(0, os.path.dirname(__file__))

from skills_manager import SkillsManager

def verify_limit_expansion():
    print("Initializing Skills Manager...")
    mgr = SkillsManager()
    
    task_text = "Build a React frontend with TypeScript, FastAPI backend, PostgreSQL database, and AWS deployment with CI/CD."
    agent_name = "planner"
    
    print(f"\nTask: {task_text}")
    print(f"Agent: {agent_name}")
    
    # Use default parameters (should now be limit=20, min_score=1.0)
    relevant_skills = mgr.find_relevant_skills(task_text, agent_name)
    
    print(f"\nFound {len(relevant_skills)} relevant skills (Default limit is now 20).")
    for i, skill in enumerate(relevant_skills, 1):
        print(f"{i:2}. {skill.get('name')} (score: {skill.get('_score', 0):.2f})")
    
    if len(relevant_skills) > 5:
        print("\n[SUCCESS] Successfully returned more than 5 skills!")
    else:
        print("\n[FAILURE] Still limited to 5 or fewer skills.")

if __name__ == "__main__":
    verify_limit_expansion()
