import json, os
from datetime import datetime
from config import TASK_FILE
import fcntl
from dotenv import load_dotenv
import random

def _atomic_write_json(path: str, data: list):
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)

def _parse_system_brief():
    """Parse the system brief to understand the agent's overall purpose."""
    # Import agent module to get the runtime SYSTEM_BRIEF (which may be custom)
    import agent
    system_brief = agent.SYSTEM_BRIEF.strip()
    
    if not system_brief:
        # Fallback to .env if runtime is empty
        load_dotenv()
        system_brief = os.getenv("SYSTEM_BRIEF", "")
    
    if not system_brief:
        return "current developments and emerging trends"
    
    # Return the full system brief as the research domain
    # This allows the task generator to work with any topic
    return system_brief

def _get_covered_aspects(research_domain: str, num_recent: int = 5) -> set:
    """Analyze recent tasks to identify which aspects have been covered."""
    try:
        from memory import retrieve_from_memory
        
        # Get recent completed tasks
        recent_tasks = retrieve_from_memory(
            query=research_domain,
            k=num_recent,
            vector_type="task_result"
        )
        
        # Extract key terms from completed tasks using GENERIC keywords
        covered_aspects = set()
        aspect_keywords = {
            "recent_developments": ["recent", "developments", "latest", "new", "advances"],
            "emerging_trends": ["emerging", "trends", "evolving", "patterns"],
            "challenges": ["challenges", "opportunities", "issues", "problems"],
            "insights": ["insights", "discoveries", "findings", "observations"],
            "case_studies": ["case studies", "examples", "incidents", "reports", "specific"],
            "deep_dive": ["deep-dive", "specific aspects", "detailed", "in-depth"],
            "methods": ["methods", "techniques", "approaches", "ways"],
            "best_practices": ["best practices", "recommendations", "guidelines", "tips"],
            "comparison": ["compare", "comparison", "different approaches", "options"],
            "impact": ["impact", "implications", "effects", "consequences", "practical"]
        }
        
        for task in recent_tasks:
            text = task.get("text", "").lower()
            for aspect, keywords in aspect_keywords.items():
                if any(keyword in text for keyword in keywords):
                    covered_aspects.add(aspect)
        
        return covered_aspects
    except Exception:
        # If memory retrieval fails, return empty set
        return set()

def generate_new_tasks():
    """Safely add ONE new auto task if and only if there are no pending tasks.
    Uses a file lock to avoid duplicate IDs across processes.
    """
    with open(TASK_FILE, "r+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            # Load existing tasks
            try:
                tasks = json.load(f)
                if not isinstance(tasks, list):
                    tasks = []
            except Exception:
                tasks = []

            # Early return if tasks are pending - but don't manually release lock
            if any(t.get("status") == "pending" for t in tasks):
                return  # Lock will be released in finally block

            # Calculate new ID safely - handle malformed tasks
            task_ids = []
            for t in tasks:
                task_id = t.get("id")
                if isinstance(task_id, int) and task_id >= 0:
                    task_ids.append(task_id)
            
            new_id = max(task_ids, default=0) + 1
            
            # Create new task with validation using system brief
            research_domain = _parse_system_brief()
            
            # Analyze what has already been covered
            covered_aspects = _get_covered_aspects(research_domain)
            
            # Define GENERIC task templates that work for ANY domain
            all_task_templates = [
                ("recent_developments", f"Research the latest developments and recent advances related to: {research_domain}"),
                ("emerging_trends", f"Investigate current trends and patterns related to: {research_domain}"),
                ("challenges", f"Analyze current challenges and opportunities related to: {research_domain}"),
                ("insights", f"Explore new insights and key discoveries about: {research_domain}"),
                ("case_studies", f"Document specific examples and case studies related to: {research_domain}"),
                ("deep_dive", f"Conduct a deep-dive into specific aspects of: {research_domain}"),
                ("methods", f"Analyze methods and techniques related to: {research_domain}"),
                ("best_practices", f"Research best practices and recommendations for: {research_domain}"),
                ("comparison", f"Compare different approaches and options for: {research_domain}"),
                ("impact", f"Assess real-world impact and practical implications of: {research_domain}")
            ]
            
            # Prioritize unexplored aspects
            unexplored_templates = [
                (aspect, desc) for aspect, desc in all_task_templates 
                if aspect not in covered_aspects
            ]
            
            # Choose task: prefer unexplored, fallback to random if all explored
            if unexplored_templates:
                task_description = random.choice(unexplored_templates)[1]
            else:
                # All aspects covered - add temporal specificity
                base_template = random.choice(all_task_templates)[1]
                month_year = datetime.utcnow().strftime("%B %Y")
                task_description = f"{base_template} - Focus on {month_year}"
            
            new_task = {
                "id": new_id,
                "description": f"Auto task {new_id}: {task_description}",
                "status": "pending",
                "priority": 1,
                "created_at": datetime.utcnow().isoformat() + "Z"
            }
            tasks.append(new_task)

            # Write back to file
            f.seek(0); f.truncate()
            json.dump(tasks, f, indent=2)
            f.flush(); os.fsync(f.fileno())
            
        finally:
            # CRITICAL FIX: Always release lock in finally block
            fcntl.flock(f, fcntl.LOCK_UN)
