from src.indexing import build_entity_index
import re


def extract_entities(question):
    """
    Extract potential entities using a more robust heuristic.
    Matches sequences of capitalized words (e.g., 'Alice Sharma').
    """
    # Matches sequences of capitalized words like "Alice Sharma" or "New York"
    potential = re.findall(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b", question)

    # Filter out common SQL keywords or start-of-sentence words that are not entities
    # This is a basic filter, can be expanded.
    excluded = {
        "Show",
        "List",
        "Find",
        "What",
        "How",
        "Select",
        "Count",
        "Sum",
        "Avg",
        "Total",
    }
    potential = [p for p in potential if p not in excluded]

    return list(set(potential))


def get_corrections(question, distance_threshold=1.3):
    """
    Checks potential entities in the question against the entity index.
    Uses vector distance. Smaller distance = more similar.
    Distance ~1.2-1.3 seems to be the sweet spot for these embeddings.
    """
    vectordb = build_entity_index()
    potential_entities = extract_entities(question)

    corrections = {}
    for entity in potential_entities:
        # search_with_score returns distance (L2 by default in Chroma)
        results = vectordb.similarity_search_with_score(entity, k=1)
        if results:
            doc, distance = results[0]
            # Threshold needs to be tuned. 0.0 is exact match.
            if 0.01 < distance < distance_threshold:
                corrections[entity] = doc.page_content

    return corrections


def apply_corrections(question):
    """
    Applies corrections to the question and returns the corrected question
    and a list of changes made.
    """
    corrections = get_corrections(question)
    corrected_question = question
    changes = []

    for original, fixed in corrections.items():
        corrected_question = corrected_question.replace(original, fixed)
        changes.append(f"Corrected '{original}' to '{fixed}'")

    return corrected_question, changes


if __name__ == "__main__":
    # Test correction with a known name typo
    q = "Show orders for Willam Stephens in West Carmn"
    cq, logs = apply_corrections(q)
    print("Original:", q)
    print("Corrected:", cq)
    print("Logs:", logs)
