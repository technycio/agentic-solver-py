import logging
from typing import Optional

import pypdf
import docx2txt

# Get logger for this module
logger = logging.getLogger("agentic_lab.file_processor")

# Supported file types
SUPPORTED_FILE_TYPES = ('txt', 'pdf', 'docx', 'doc')


def extract_text(file_path: str, file_type: Optional[str]) -> str:
    """
    Extract text from various file types using direct libraries.
    
    Args:
        file_path: Path to the file to extract text from.
        file_type: File type (txt, pdf, docx, doc). If None, will be inferred.
        
    Returns:
        Extracted text content as a string.
        
    Raises:
        Exception: If extraction fails due to file access or processing errors.
    """
    ft = (file_type or "").lower()
    
    # Log the processing attempt
    logger.info(f"Attempting to extract text from {file_path} (type: {ft})")

    try:
        if ft == "txt":
            with open(file_path, 'r', encoding='utf-8') as f:
                text_content = f.read()
            
        elif ft == "pdf":
            with open(file_path, 'rb') as f:
                pdf_reader = pypdf.PdfReader(f)
                text_content = ""
                for page in pdf_reader.pages:
                    text_content += page.extract_text() + "\n"
            
        elif ft in ("docx", "doc"):
            text_content = docx2txt.process(file_path)
            
        else:
            # Handle unsupported file types
            logger.warning(f"Unsupported file type '{ft}'. Supported types: {SUPPORTED_FILE_TYPES}")
            return ""
        
        logger.info(f"Successfully extracted {len(text_content)} chars from {file_path}")
        return text_content
        
    except Exception as e:
        logger.error(f"Failed to extract text from {file_path}: {e}")
        raise
