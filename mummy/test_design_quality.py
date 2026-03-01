import os
import sys
from pathlib import Path

# Add mummy to path
sys.path.append(str(Path(__file__).parent))

from ai_interface import get_ai_interface

def test_design_research_quality():
    print("Testing Design Research Quality...")
    ai = get_ai_interface()
    
    # Load the new prompt
    prompt_path = Path("agents/design_research_prompt.txt")
    with open(prompt_path, "r") as f:
        system_prompt = f.read()
    
    # Simple project context
    project_context = {
        "industry": "Luxury Hospitality",
        "target_audience": "Affluent coffee connoisseurs",
        "interaction_type": "Marketing & Reservation",
        "emotional_tone": "Sophisticated, warm, and exclusive",
        "cultural_context": "Global urban elite",
        "semantic_keywords": "artisanal, heritage, craftsmanship, velvet, espresso",
        "design_patterns": "minimalism, high-contrast, tactile",
        "sentiment_score": 0.9,
        "confidence": 1.0,
        "competitive_analysis": "Blue Bottle, Starbucks Reserve, luxury hotel cafes",
        "artifacts_path": ".artifacts/test_run",
        "plan": "Build a landing page for 'The Obsidian Bean' luxury coffee shop.",
        "architecture": "Next.js frontend, Supabase backend.",
        "contextual_intelligence": "{}"
    }
    
    # Format prompt
    formatted_prompt = system_prompt.format(**project_context)
    
    user_message = "Research design patterns and color palettes for 'The Obsidian Bean' luxury coffee shop. Remember the strict font rules and stance mandate."
    
    print("Calling Design Research Agent...")
    response = ai.call_model(
        system_prompt=formatted_prompt,
        user_message=user_message,
        agent_name="design_research"
    )
    
    content = response['content']
    print("\n--- DESIGN RESEARCH OUTPUT SUBSET ---")
    print(content[:1000])
    print("\n--- ANALYSIS ---")
    
    # Check for blacklisted fonts
    bad_fonts = ["Inter", "Roboto", "Lato"]
    found_bad = [f for f in bad_fonts if f.lower() in content.lower()]
    
    # Check for stance mandate
    # We look for common keywords or headers that indicate a stance
    has_stance = "Aesthetic Stance" in content or "Stance" in content
    
    if found_bad:
        print(f"❌ FAILURE: Found blacklisted fonts: {found_bad}")
    else:
        print("✅ SUCCESS: No blacklisted fonts found.")
        
    if has_stance:
        print("✅ SUCCESS: Aesthetic Stance identified.")
    else:
        print("❌ FAILURE: No explicit Aesthetic Stance found.")

if __name__ == "__main__":
    test_design_research_quality()
