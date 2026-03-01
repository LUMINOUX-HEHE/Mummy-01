#!/usr/bin/env python3
"""
Test script for the Skills Manager
Verifies that skills are being loaded correctly
"""

import sys
import os

# Add the mummy directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'mummy'))

from skills_manager import SkillsManager


def test_skill_loading():
    """Test that skills can be loaded correctly"""
    print("=" * 80)
    print("SKILLS MANAGER TEST")
    print("=" * 80)
    print()

    # Initialize the skills manager
    print("1. Initializing Skills Manager...")
    skills_manager = SkillsManager()
    print()

    # Get statistics
    print("2. Getting Statistics...")
    stats = skills_manager.get_statistics()
    print(f"   Total skills in index: {stats['total_skills']}")
    print(f"   Skills base path: {stats['skills_base_path']}")
    print(f"   Skills index path: {stats['skills_index_path']}")
    print()

    # Verify skill loading
    print("3. Verifying Skill Loading...")
    verification = skills_manager.verify_skill_loading(sample_size=10)
    print()

    # Test context detection
    print("4. Testing Context Detection...")
    test_tasks = [
        ("Build a React frontend with TypeScript", "frontend_coding"),
        ("Create a Python FastAPI backend with PostgreSQL", "backend_coding"),
        ("Design a full-stack e-commerce application", "planner"),
        ("Implement authentication with JWT", "backend_coding"),
        ("Build a mobile app with React Native", "frontend_coding"),
    ]

    for task_text, agent_name in test_tasks:
        print(f"\n   Task: {task_text}")
        print(f"   Agent: {agent_name}")

        # Detect contexts
        contexts = skills_manager.detect_context_from_task(task_text)
        print(f"   Detected contexts: {', '.join(contexts) if contexts else 'None'}")

        # Find relevant skills
        relevant_skills = skills_manager.find_relevant_skills(task_text, agent_name, limit=5)
        print(f"   Found {len(relevant_skills)} relevant skills:")
        for i, skill in enumerate(relevant_skills, 1):
            print(f"     {i}. {skill.get('name')} (score: {skill.get('_score', 0):.2f})")

    print()
    print("=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)

    # Print final statistics
    print("\nFinal Statistics:")
    final_stats = skills_manager.get_statistics()
    print(f"  Skills loaded: {final_stats['skills_loaded']}")
    print(f"  Skills failed: {final_stats['skills_failed']}")
    print(f"  Skills cached: {final_stats['skills_cached']}")
    print(f"  Cache size: {final_stats['cache_size']}")

    # Return success if no failures
    if verification['failed'] == 0:
        print("\n[OK] All tests passed!")
        return 0
    else:
        print(f"\n[FAIL] {verification['failed']} skill(s) failed to load")
        return 1


if __name__ == "__main__":
    sys.exit(test_skill_loading())
