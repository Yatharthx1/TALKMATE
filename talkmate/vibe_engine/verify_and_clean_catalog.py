"""
Master Catalog Merger for TALKMATE Vibe Engine.
Combines emoji_catalog.json and genz_emoji_dictionary.json into a single
super-enriched, deduplicated local vector database.
"""
import json
import os

def merge_catalogs():
    base_dir = os.path.dirname(__file__)
    catalog_path = os.path.join(base_dir, "emoji_catalog.json")
    genz_dict_path = os.path.join(base_dir, "genz_emoji_dictionary.json")

    emoji_map = {}

    def ingest_data(items, is_genz_dict=False):
        for item in items:
            char = item.get("emoji")
            if not char:
                continue

            # Extracts anchors from 'anchors' or 'example_phrases'
            anchors = item.get("anchors", [])
            if "example_phrases" in item:
                anchors.extend(item.get("example_phrases", []))
            if "cultural_meaning" in item:
                anchors.append(item.get("cultural_meaning"))

            tags = item.get("tags", [])
            if "mood" in item:
                tags.append(item["mood"])

            if char not in emoji_map:
                emoji_map[char] = {
                    "id": item.get("id", f"emoji_{len(emoji_map)}"),
                    "emoji": char,
                    "category": item.get("category", "genz_reaction" if is_genz_dict else "general"),
                    "sentiment": item.get("sentiment", "neutral"),
                    "tags": list(dict.fromkeys(tags)),
                    "anchors": list(dict.fromkeys([a for a in anchors if a]))
                }
            else:
                existing = emoji_map[char]
                for t in tags:
                    if t and t not in existing["tags"]:
                        existing["tags"].append(t)
                for a in anchors:
                    if a and a not in existing["anchors"]:
                        existing["anchors"].append(a)

    # 1. Ingest existing emoji_catalog.json if exists
    if os.path.exists(catalog_path):
        try:
            with open(catalog_path, "r", encoding="utf-8") as f:
                c_data = json.load(f)
                ingest_data(c_data.get("emojis", []), is_genz_dict=False)
        except Exception as e:
            print(f"Warning reading emoji_catalog.json: {e}")

    # 2. Ingest genz_emoji_dictionary.json
    if os.path.exists(genz_dict_path):
        try:
            with open(genz_dict_path, "r", encoding="utf-8") as f:
                g_data = json.load(f)
                ingest_data(g_data, is_genz_dict=True)
        except Exception as e:
            print(f"Warning reading genz_emoji_dictionary.json: {e}")

    cleaned_emojis = list(emoji_map.values())
    categories = sorted(list({item["category"] for item in cleaned_emojis}))
    total_anchors = sum(len(item["anchors"]) for item in cleaned_emojis)

    final_catalog = {
        "version": "3.0_GENZ_HYBRID",
        "description": "TALKMATE Deep GenZ Local Vector Emoji Catalog",
        "total_emojis": len(cleaned_emojis),
        "total_anchors": total_anchors,
        "categories": categories,
        "emojis": cleaned_emojis
    }

    with open(catalog_path, "w", encoding="utf-8") as f:
        json.dump(final_catalog, f, ensure_ascii=False, indent=2)

    print(f"[SUCCESS] Super-Enriched Catalog Merged!")
    print(f" -> Unique Emojis: {len(cleaned_emojis)}")
    print(f" -> Total Semantic Anchors: {total_anchors}")
    print(f" -> Categories ({len(categories)}): {', '.join(categories)}")

if __name__ == "__main__":
    merge_catalogs()
