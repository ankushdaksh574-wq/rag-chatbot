import re

def sanitize_collection_name(filename: str) -> str:
    # Remove .pdf extension
    name = filename.replace(".pdf", "")
    # Replace any invalid character with underscore
    name = re.sub(r'[^a-zA-Z0-9._-]', '_', name)
    # Remove leading/trailing non-alphanumeric chars
    name = name.strip('._-')
    # Collapse multiple underscores
    name = re.sub(r'_+', '_', name)
    # Ensure min length of 3
    if len(name) < 3:
        name = name + "_doc"
    # Truncate to 512 chars
    return name[:512]
