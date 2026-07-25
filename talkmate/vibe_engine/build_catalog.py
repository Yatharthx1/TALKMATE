"""
Pure Feeling & Emotional Vibe Knowledge Base Generator for TALKMATE Vibe Engine.
Focuses 100% on emotional feelings, moods, GenZ reactions, and tone instead of literal object nouns.
Includes specialized anchors for Game of Thrones & House of the Dragon style royal banter.
"""
import json
import os

EMOJI_DATA = [
    # 1. HYPE, EUPHORIA & PEAK ENERGY
    {
        "id": "fire_hype",
        "emoji": "🔥",
        "category": "feelings_hype",
        "sentiment": "positive",
        "tags": ["hype", "insane", "lit", "masterpiece", "epic"],
        "anchors": [
            "that line was insane", "cooked so hard", "this is absolute fire",
            "unbelievable performance", "masterpiece", "too good", "going crazy",
            "peak quality", "next level", "on another level", "going wild",
            "blazing", "unreal energy", "firewood", "we must act"
        ]
    },
    {
        "id": "speaking_head_preach",
        "emoji": "🗣️",
        "category": "feelings_preach",
        "sentiment": "positive",
        "tags": ["preach", "facts", "spitting", "loud_truth"],
        "anchors": [
            "spitting facts", "bilkul sahi bola", "say it louder for the people in the back",
            "he is speaking the truth", "preach brother", "tell them",
            "zero lies told", "straight facts", "let him speak", "loud and clear",
            "weak men shout dangerous men whisper"
        ]
    },
    {
        "id": "hundred_validation",
        "emoji": "💯",
        "category": "feelings_validation",
        "sentiment": "positive",
        "tags": ["perfection", "100_percent", "absolute_truth"],
        "anchors": [
            "one hundred percent", "spot on", "could not agree more",
            "facts no cap", "pure truth", "valid point", "abso-freaking-lutely",
            "completely correct", "true to the core"
        ]
    },
    {
        "id": "rocket_launch",
        "emoji": "🚀",
        "category": "feelings_hype",
        "sentiment": "positive",
        "tags": ["growth", "unstoppable", "taking_off"],
        "anchors": [
            "we are taking off", "to the moon", "unstoppable momentum",
            "launching to massive success", "skyrocketing", "exponential growth",
            "nothing can stop us now", "full speed ahead"
        ]
    },

    # 2. RELIEF, PEACE & AESTHETIC
    {
        "id": "relieved_sigh",
        "emoji": "😮‍💨",
        "category": "feelings_relief",
        "sentiment": "positive",
        "tags": ["sigh_of_relief", "thank_god", "disaster_averted", "finally_fixed"],
        "anchors": [
            "what a relief", "finally fixed it", "thank god that is over",
            "sigh of relief", "whew that was close", "disaster averted",
            "crisis resolved", "finally working now", "troubleshooting complete",
            "we survived that", "feeling at ease now", "problem solved at last"
        ]
    },
    {
        "id": "relieved_smile",
        "emoji": "😌",
        "category": "feelings_relief",
        "sentiment": "positive",
        "tags": ["inner_peace", "calm", "chill"],
        "anchors": [
            "feeling so peaceful", "smooth sailing now", "all good now",
            "chill vibes", "no stress anymore", "feeling serene", "relaxing night",
            "forgive the interruption", "pardon me", "carry on"
        ]
    },

    # 3. DISRESPECT, MIDDLE FINGER & COLD FLEX
    {
        "id": "middle_finger_disrespect",
        "emoji": "🖕",
        "category": "feelings_disrespect",
        "sentiment": "negative",
        "tags": ["middle_finger", "fuck_off", "screw_you", "disrespect"],
        "anchors": [
            "middle finger to you", "screw off", "fuck off",
            "collars suit those who enjoy pretending obedience is honor",
            "easier to mock", "screw you", "get lost", "pure disrespect"
        ]
    },
    {
        "id": "clown_fool",
        "emoji": "🤡",
        "category": "feelings_clown",
        "sentiment": "negative",
        "tags": ["clown", "fool", "joke", "absurd"],
        "anchors": [
            "he is a fool he is worse than a fool", "you are a clown",
            "clown behavior", "what a joke", "total clown show", "foolish move",
            "absurd nonsense", "remarkable journey"
        ]
    },
    {
        "id": "rolling_eyes_lame",
        "emoji": "🙄",
        "category": "feelings_eyeroll",
        "sentiment": "negative",
        "tags": ["eye_roll", "whatever", "lame", "annoyed"],
        "anchors": [
            "whatever bro", "rolling my eyes", "so lame", "how boring",
            "pathetic attempt", "lame excuse", "my souls"
        ]
    },
    {
        "id": "cold_smirk",
        "emoji": "😏",
        "category": "feelings_cold_smirk",
        "sentiment": "positive",
        "tags": ["smirk", "sarcastic_grin"],
        "anchors": [
            "defeat has a curious way of polishing the tongue",
            "remarkably honest since losing influence",
            "smirking at you", "sarcastic grin"
        ]
    },
    {
        "id": "chef_kiss_masterclass",
        "emoji": "🤌",
        "category": "feelings_masterclass",
        "sentiment": "positive",
        "tags": ["masterclass", "chef_kiss", "cold_burn"],
        "anchors": [
            "courage seems to grow wherever numbers do",
            "chains I assumed you preferred collars",
            "immaculate roast", "exquisite insult", "masterclass response",
            "perfected the art", "I understand your misgivings"
        ]
    },
    {
        "id": "crown_throne_power",
        "emoji": "👑",
        "category": "feelings_power",
        "sentiment": "positive",
        "tags": ["power", "throne", "authority"],
        "anchors": [
            "speaking as though the throne belongs to you",
            "throne belongs to whoever can sit without trembling",
            "gripping the armrests as if they will run away",
            "speak to your king my lord the king",
            "hand of the king is welcome at all small council meetings",
            "father is hand of the king", "for the good of the realm",
            "royal flex", "king energy", "ruler of the realm"
        ]
    },

    # 4. CAP, DISBELIEF & SNAKE BETRAYAL
    {
        "id": "cap_hat_lying",
        "emoji": "🧢",
        "category": "feelings_cap",
        "sentiment": "negative",
        "tags": ["cap", "empty_promises", "fake_bravery"],
        "anchors": [
            "generous with promises deliveries arrive empty",
            "remarkably brave since surrounding yourself with soldiers",
            "that is total cap", "fake bravery", "empty talk", "all talk no action"
        ]
    },
    {
        "id": "skeptical_eyebrow",
        "emoji": "🤨",
        "category": "feelings_skeptical",
        "sentiment": "negative",
        "tags": ["suspicious", "doubt", "warning"],
        "anchors": [
            "you mistake patience for weakness",
            "mistake silence for plotting",
            "careful speaking as though", "suspicious move",
            "doubting your motives", "side eye"
        ]
    },
    {
        "id": "snake_betrayal",
        "emoji": "🐍",
        "category": "feelings_snake",
        "sentiment": "negative",
        "tags": ["betrayal", "treason", "loyalty_shifts"],
        "anchors": [
            "your loyalty changes with the wind",
            "snake behavior", "traitor", "backstabber", "two faced",
            "whispers of a traitor", "hill tribes"
        ]
    },

    # 5. THREATS, BLOODTHIRST & RAGE
    {
        "id": "bloodthirst_spill_blood",
        "emoji": "🩸",
        "category": "feelings_bloodthirst",
        "sentiment": "negative",
        "tags": ["blood", "spill_blood", "slay", "execution"],
        "anchors": [
            "wish to spill blood", "spill blood", "child's blood",
            "slay reneira", "slay", "monstrous crime",
            "bloodthirst", "vengeance", "slaughter", "realm will bleed"
        ]
    },
    {
        "id": "skull_crossbones_lethal",
        "emoji": "☠️",
        "category": "feelings_lethal",
        "sentiment": "negative",
        "tags": ["lethal", "death_threat", "skull_crossbones"],
        "anchors": [
            "making room for your head", "head on a spike",
            "have your head on a spike", "decapitation threat",
            "lethal threat", "death sentence"
        ]
    },
    {
        "id": "chains_rage",
        "emoji": "⛓️",
        "category": "feelings_chains",
        "sentiment": "negative",
        "tags": ["chains", "imprisonment", "threat"],
        "anchors": [
            "leave this hall in chains", "one more insult",
            "imprisonment threat", "put you in chains", "bound",
            "in bed with an ugly woman"
        ]
    },
    {
        "id": "swearing_rage",
        "emoji": "🤬",
        "category": "feelings_rage",
        "sentiment": "negative",
        "tags": ["furious", "ultimatum", "pure_rage"],
        "anchors": [
            "one more insult and you will leave", "furious threat",
            "unacceptable disrespect", "raging ultimatum",
            "you murdered innocent men", "curse your name",
            "hanged from the walls of the city", "commit murder on the word",
            "he is a fool he is worse than a fool", "vile thing"
        ]
    },
    {
        "id": "dagger_menace",
        "emoji": "🗡️",
        "category": "feelings_menace",
        "sentiment": "negative",
        "tags": ["assassination", "menace", "blade"],
        "anchors": [
            "assassinate a girl", "dangerous men whisper",
            "execution threat", "cold blooded threat"
        ]
    },

    # 6. PANIC, BURNOUT & CURIOSITY
    {
        "id": "skull_dead_roast",
        "emoji": "💀",
        "category": "feelings_dead",
        "sentiment": "negative",
        "tags": ["dead", "destroyed", "dead_roast"],
        "anchors": [
            "steel rusts bad decisions survive generations",
            "I don't fear your army I fear your judgment",
            "dishonor yourself forever if you do this", "fear and",
            "bro got destroyed", "dead roast", "im dead"
        ]
    },
    {
        "id": "loudly_crying_panic",
        "emoji": "😭",
        "category": "feelings_panic",
        "sentiment": "negative",
        "tags": ["screaming", "disaster", "crying"],
        "anchors": [
            "I am screaming", "everything is breaking", "disaster strikes",
            "why is this happening", "im crying right now"
        ]
    },
    {
        "id": "weary_face_struggle",
        "emoji": "😩",
        "category": "feelings_struggle",
        "sentiment": "negative",
        "tags": ["agony", "struggle", "pain"],
        "anchors": [
            "this pain is unbearable", "why is it so difficult", "so exhausting",
            "can't take this anymore", "pure agony", "so many adventures"
        ]
    },
    {
        "id": "melting_burnout",
        "emoji": "🫠",
        "category": "feelings_burnout",
        "sentiment": "negative",
        "tags": ["melting", "burnout", "exhausted"],
        "anchors": [
            "I am melting", "everything is falling apart", "drained completely",
            "at least I did something"
        ]
    },
    {
        "id": "rolling_laughing",
        "emoji": "🤣",
        "category": "feelings_hilarity",
        "sentiment": "positive",
        "tags": ["hilarious", "cracking_up", "dying_laughing"],
        "anchors": [
            "literally dying right now laughing", "cracking up so hard",
            "funniest thing ever", "haha I can't stop laughing", "too funny",
            "pissed off the edge of the wall"
        ]
    },
    {
        "id": "thinking_curiosity",
        "emoji": "🤔",
        "category": "feelings_curiosity",
        "sentiment": "neutral",
        "tags": ["wondering", "curious", "pondering"],
        "anchors": [
            "what are you doing here", "what is this", "wondering why",
            "curious to know", "good question", "what then", "is it not wise",
            "do you think honor keeps them in line"
        ]
    }
]

def generate_catalog():
    base_dir = os.path.dirname(__file__)
    catalog_path = os.path.join(base_dir, "emoji_catalog.json")
    root_catalog_path = os.path.join(base_dir, "..", "..", "emoji_catalog.json")

    catalog = {
        "version": "8.0_GOT_HOTD_REFINED",
        "description": "TALKMATE Pure Emotional Feeling Vector Catalog with Refined GOT/HOTD Anchors",
        "total_emojis": len(EMOJI_DATA),
        "total_anchors": sum(len(item["anchors"]) for item in EMOJI_DATA),
        "categories": sorted(list({item["category"] for item in EMOJI_DATA})),
        "emojis": EMOJI_DATA
    }

    with open(catalog_path, "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)

    if os.path.exists(os.path.dirname(root_catalog_path)):
        with open(root_catalog_path, "w", encoding="utf-8") as f:
            json.dump(catalog, f, ensure_ascii=False, indent=2)

    print(f"[SUCCESS] Pure Feeling Catalog Generated!")
    print(f" -> Emojis: {len(EMOJI_DATA)}")
    print(f" -> Total Emotional Anchors: {catalog['total_anchors']}")

if __name__ == "__main__":
    generate_catalog()
