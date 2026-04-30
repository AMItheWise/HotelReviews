import re
from datetime import datetime

def clean_html(text: str) -> str:
    """Remove HTML tags and excessive whitespace."""
    if not text:
        return ""
    clean = re.sub(r'<[^>]+>', ' ', text)
    return clean_text(" ".join(clean.split()))

def clean_text(text: str) -> str:
    """Fix smart quotes and weird unicode encoding issues common in scraping."""
    if not text:
        return ""
    # Replace smart quotes with straight quotes
    text = text.replace('“', '"').replace('”', '"')
    text = text.replace('‘', "'").replace('’', "'")
    text = text.replace('–', '-').replace('—', '-')
    text = text.replace('…', '...')
    # Some unicode might be mangled
    text = text.encode('utf-8', 'ignore').decode('utf-8')
    return text.strip()

def normalize_date(date_str: str) -> str:
    """Attempt to normalize a date string to YYYY-MM-DD."""
    if not date_str:
        return "unknown"
    
    date_str = clean_html(date_str)
    
    # Try common formats
    formats = [
        "%Y-%m-%d", "%b %d, %Y", "%B %d, %Y", 
        "%d %b %Y", "%d %B %Y", "%m/%d/%Y"
    ]
    
    for fmt in formats:
        try:
            parsed = datetime.strptime(date_str, fmt)
            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            pass
            
    # Return as-is if we couldn't parse it
    return date_str

def normalize_score_0_10(score_str: str) -> str:
    """Try to convert various score formats into a 0-10 scale."""
    if not score_str:
        return "unknown"
        
    score_str = clean_html(score_str).lower()
    
    # Check for "X out of Y" or "X/Y"
    match = re.search(r'([\d.]+)\s*(?:out of|/)\s*([\d.]+)', score_str)
    if match:
        try:
            val = float(match.group(1))
            max_val = float(match.group(2))
            if max_val > 0:
                normalized = (val / max_val) * 10
                return f"{normalized:.1f}"
        except ValueError:
            pass
            
    # Just extract the first number if it looks like a score out of 5 or 10
    match = re.search(r'^([\d.]+)$', score_str.strip())
    if match:
        try:
            val = float(match.group(1))
            if val <= 5.0:
                return f"{val * 2:.1f}"
            elif val <= 10.0:
                return f"{val:.1f}"
        except ValueError:
            pass
            
    return "unknown"
