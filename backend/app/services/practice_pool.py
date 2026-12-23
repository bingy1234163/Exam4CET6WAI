"""Built-in CET-6 practice pool & smart unseen selector for Pool-First 'Practice Similar'."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def _norm_subsection(section: str, subsection: str) -> str:
    sub = (subsection or "").strip().lower()
    sec = (section or "").strip().lower()
    if sec == "listening":
        if sub in ("long_conversations", "listening.long_conversations"):
            return "listening.long_conversations"
        if sub in ("passages", "listening.passages"):
            return "listening.passages"
        return "listening.lectures"
    if sec == "reading":
        if sub in ("reading_a_banked_cloze", "banked_cloze", "reading.a"):
            return "reading_a_banked_cloze"
        if sub in ("reading_b_matching", "matching", "reading.b"):
            return "reading_b_matching"
        return "reading_c_careful"
    if sec in ("writing", "translation"):
        if sub == "translation" or sec == "translation":
            return "translation"
        return "writing"
    return sub or "listening.lectures"


PRACTICE_POOL: List[Dict[str, Any]] = [
    # ==================== LISTENING: LONG CONVERSATIONS ====================
    {
        "id": "pool-lc-01",
        "section": "listening",
        "subsection": "listening.long_conversations",
        "title": "Campus Lab Internship vs. Summer Seminar",
        "difficulty": 425,
        "error_tags": ["distractor_trap", "detail_recall"],
        "payload": {
            "id": "pool-lc-01",
            "title": "Campus Lab Internship vs. Summer Seminar",
            "script": (
                "W: David, have you decided whether to join the summer robotics seminar or take Professor Lin's lab internship?\n"
                "M: I originally planned to attend the seminar because it only runs three weeks, leaving July free for travel.\n"
                "W: That sounds relaxing, though Professor Lin's internship usually leads to a co-authored paper.\n"
                "M: Exactly. After talking with two seniors yesterday, I realized a published dataset matters far more for graduate applications than a short certificate.\n"
                "W: What about housing on campus during July and August?\n"
                "M: The engineering department subsidizes half the dorm fee for full-time lab interns, so it's actually cheaper than my original travel plan."
            ),
            "questions": [
                {
                    "number": 901,
                    "stem": "Why did the man initially prefer the summer robotics seminar?",
                    "options": {
                        "A": "It offers a guaranteed research publication.",
                        "B": "It lasts only three weeks and leaves time for travel.",
                        "C": "It covers all campus dormitory fees.",
                        "D": "Professor Lin strongly recommended it.",
                    },
                    "answer": "B",
                    "explanation": "He says 'it only runs three weeks, leaving July free for travel' before changing his mind.",
                },
                {
                    "number": 902,
                    "stem": "What convinced the man to choose the lab internship instead?",
                    "options": {
                        "A": "Advice from senior students about graduate applications.",
                        "B": "A higher monthly stipend from the department.",
                        "C": "The cancellation of the robotics seminar.",
                        "D": "A mandatory graduation requirement.",
                    },
                    "answer": "A",
                    "explanation": "After talking with two seniors, he realized a published dataset matters far more for graduate applications.",
                },
                {
                    "number": 903,
                    "stem": "How will the man handle summer housing costs?",
                    "options": {
                        "A": "He will commute from his parents' home.",
                        "B": "He will share an off-campus apartment with seniors.",
                        "C": "The department subsidizes half of his dorm fee.",
                        "D": "The seminar organizers pay for his accommodation.",
                    },
                    "answer": "C",
                    "explanation": "He explicitly states the engineering department subsidizes half the dorm fee for full-time lab interns.",
                },
            ],
        },
    },
    {
        "id": "pool-lc-02",
        "section": "listening",
        "subsection": "listening.long_conversations",
        "title": "Library Late-Night Study Space Redesign",
        "difficulty": 500,
        "error_tags": ["inference", "contrast_signpost"],
        "payload": {
            "id": "pool-lc-02",
            "title": "Library Late-Night Study Space Redesign",
            "script": (
                "M: Professor Chen, our student committee surveyed 600 undergraduates about extending main library hours past midnight.\n"
                "W: I saw the headline numbers—nearly 80 percent voted yes. However, did the survey ask whether they need book stacks or just quiet seating?\n"
                "M: Actually, over two-thirds only wanted power outlets, reliable Wi-Fi, and group booths rather than physical reference collections.\n"
                "W: That changes our staffing budget dramatically. Keeping the entire five-story building staffed overnight would triple security costs, whereas converting the ground-floor atrium into a 24-hour zone requires just one card-access gate.\n"
                "M: And students preparing for CET-6 or finals could book acoustic pods there without disturbing silent readers."
            ),
            "questions": [
                {
                    "number": 904,
                    "stem": "What reservation did Professor Chen raise after seeing the survey?",
                    "options": {
                        "A": "Too few undergraduates participated in the survey.",
                        "B": "Whether students actually needed physical book stacks overnight.",
                        "C": "Wi-Fi signals were too weak on the upper floors.",
                        "D": "Most students preferred studying in their dormitories.",
                    },
                    "answer": "B",
                    "explanation": "After 'However', she asks whether students need book stacks or just quiet seating.",
                },
                {
                    "number": 905,
                    "stem": "Why does Professor Chen favor converting the ground-floor atrium?",
                    "options": {
                        "A": "It avoids tripling overnight security and staffing costs.",
                        "B": "It already houses the entire reference collection.",
                        "C": "Upper floors are closed for structural repairs.",
                        "D": "Students voted against using the upper floors.",
                    },
                    "answer": "A",
                    "explanation": "Keeping all five stories staffed would triple security costs, whereas the atrium needs only a card-access gate.",
                },
                {
                    "number": 906,
                    "stem": "What feature will help students who need to practice speaking or group work?",
                    "options": {
                        "A": "Extended desk loans.",
                        "B": "Free overnight tutoring.",
                        "C": "Bookable acoustic pods.",
                        "D": "Extra printer stations.",
                    },
                    "answer": "C",
                    "explanation": "The man notes students can book acoustic pods without disturbing silent readers.",
                },
            ],
        },
    },
    {
        "id": "pool-lc-03",
        "section": "listening",
        "subsection": "listening.long_conversations",
        "title": "Campus Bike-Share Maintenance Bottleneck",
        "difficulty": 425,
        "error_tags": ["detail_recall", "distractor_trap"],
        "payload": {
            "id": "pool-lc-03",
            "title": "Campus Bike-Share Maintenance Bottleneck",
            "script": (
                "W: Have you noticed how hard it is to find a working campus bike before 8 a.m. classes lately?\n"
                "M: Tell me about it. I walked past twelve bikes near the north dorm yesterday, and half had flat tires or broken chains.\n"
                "W: I assumed the university cut the fleet size, but the operations manager told me they actually added 150 new bicycles last semester.\n"
                "M: Then why are so many unusable?\n"
                "W: The bottleneck is the repair workshop—only two technicians handle the entire campus, and riders rarely report faulty bikes in the app.\n"
                "M: Maybe offering a small ride-credit reward for reporting broken bikes would speed up repairs."
            ),
            "questions": [
                {
                    "number": 907,
                    "stem": "What did the woman initially assume caused the bike shortage?",
                    "options": {
                        "A": "Students were taking bikes off campus.",
                        "B": "The university had reduced the size of the fleet.",
                        "C": "The mobile app had stopped functioning.",
                        "D": "Rainy weather had damaged the parking racks.",
                    },
                    "answer": "B",
                    "explanation": "She says 'I assumed the university cut the fleet size', before contrasting with the real cause.",
                },
                {
                    "number": 908,
                    "stem": "What is the real bottleneck according to the operations manager?",
                    "options": {
                        "A": "Shortage of replacement tires from suppliers.",
                        "B": "Insufficient parking zones near lecture halls.",
                        "C": "Only two repair technicians and low rider fault-reporting.",
                        "D": "Rising rental fees discouraging regular use.",
                    },
                    "answer": "C",
                    "explanation": "Only two technicians handle the campus and riders rarely report faulty bikes in the app.",
                },
                {
                    "number": 909,
                    "stem": "What solution does the man suggest?",
                    "options": {
                        "A": "Hiring student volunteers to guard bike racks.",
                        "B": "Giving ride-credit rewards for reporting faulty bikes.",
                        "C": "Limiting each student to one ride per morning.",
                        "D": "Replacing bicycles with electric scooters.",
                    },
                    "answer": "B",
                    "explanation": "He suggests offering a small ride-credit reward for reporting broken bikes.",
                },
            ],
        },
    },
    # ==================== LISTENING: PASSAGES ====================
    {
        "id": "pool-lp-01",
        "section": "listening",
        "subsection": "listening.passages",
        "title": "Micro-Forests Cooling Urban Neighborhoods",
        "difficulty": 425,
        "error_tags": ["detail_recall", "main_idea"],
        "payload": {
            "id": "pool-lp-01",
            "title": "Micro-Forests Cooling Urban Neighborhoods",
            "script": (
                "Across densely built Asian and European cities, urban planners are turning unused parking lots into pocket-sized 'micro-forests' no larger than a tennis court. "
                "Instead of planting a single ornamental species in neat rows, ecologists pack dozens of native shrubs and canopy trees closely together so they compete for sunlight and grow up to three times faster. "
                "Within five years, these dense plots require almost no watering or chemical fertilizer. "
                "Thermal sensors installed in three pilot neighborhoods showed that afternoon pavement temperatures dropped by nearly four degrees Celsius adjacent to micro-forests, while storm runoff fell by over forty percent."
            ),
            "questions": [
                {
                    "number": 910,
                    "stem": "How do ecologists accelerate the growth of urban micro-forests?",
                    "options": {
                        "A": "By applying weekly liquid fertilizers.",
                        "B": "By planting diverse native species densely so they compete for light.",
                        "C": "By importing fast-growing tropical trees.",
                        "D": "By installing underground heating pipes.",
                    },
                    "answer": "B",
                    "explanation": "Packing native shrubs and canopy trees closely together makes them compete for sunlight and grow faster.",
                },
                {
                    "number": 911,
                    "stem": "What happened to pavement temperatures near the pilot micro-forests?",
                    "options": {
                        "A": "They dropped by nearly four degrees Celsius in the afternoon.",
                        "B": "They remained unchanged during summer heatwaves.",
                        "C": "They fell only during winter nights.",
                        "D": "They rose slightly due to reduced wind flow.",
                    },
                    "answer": "A",
                    "explanation": "Thermal sensors showed afternoon pavement temperatures dropped by nearly four degrees Celsius.",
                },
                {
                    "number": 912,
                    "stem": "What additional environmental benefit was measured?",
                    "options": {
                        "A": "Elimination of traffic noise.",
                        "B": "A 40% reduction in storm runoff.",
                        "C": "Doubling of local property tax revenue.",
                        "D": "Complete removal of air-conditioning demand.",
                    },
                    "answer": "B",
                    "explanation": "The passage notes storm runoff fell by over forty percent.",
                },
            ],
        },
    },
    {
        "id": "pool-lp-02",
        "section": "listening",
        "subsection": "listening.passages",
        "title": "Why Handwritten Notes Still Aid Memory",
        "difficulty": 500,
        "error_tags": ["inference", "contrast_signpost"],
        "payload": {
            "id": "pool-lp-02",
            "title": "Why Handwritten Notes Still Aid Memory",
            "script": (
                "Laptops allow university students to transcribe lectures almost word for word, which feels productive during a fast-paced class. "
                "However, cognitive psychologists have repeatedly found that verbatim typing often bypasses deep comprehension. "
                "Because writing by hand is slower, students are forced to filter ideas, paraphrase definitions, and sketch causal arrows on the fly. "
                "In controlled recall experiments conducted one week after a seminar, both groups remembered simple dates equally well, yet handwritten note-takers scored significantly higher on conceptual synthesis questions."
            ),
            "questions": [
                {
                    "number": 913,
                    "stem": "Why can verbatim laptop typing undermine learning according to the passage?",
                    "options": {
                        "A": "Laptop batteries frequently run out mid-lecture.",
                        "B": "Typing word for word bypasses deep processing of ideas.",
                        "C": "Typed files are harder to search before exams.",
                        "D": "Instructors speak faster when students use laptops.",
                    },
                    "answer": "B",
                    "explanation": "After 'However', the passage notes verbatim typing often bypasses deep comprehension.",
                },
                {
                    "number": 914,
                    "stem": "How does the slower pace of handwriting help students?",
                    "options": {
                        "A": "It forces them to filter, paraphrase, and link concepts.",
                        "B": "It encourages them to record audio instead of listening.",
                        "C": "It prevents them from missing exact historical dates.",
                        "D": "It reduces the time needed to review before tests.",
                    },
                    "answer": "A",
                    "explanation": "Slower handwriting forces students to filter ideas, paraphrase, and sketch causal links.",
                },
                {
                    "number": 915,
                    "stem": "On which type of test question did handwritten note-takers clearly outperform typists?",
                    "options": {
                        "A": "Memorizing exact calendar dates.",
                        "B": "Spelling technical terms.",
                        "C": "Conceptual synthesis questions.",
                        "D": "Timed multiple-choice vocabulary lists.",
                    },
                    "answer": "C",
                    "explanation": "Both groups recalled simple dates equally, yet handwritten note-takers scored higher on conceptual synthesis.",
                },
            ],
        },
    },
    {
        "id": "pool-lp-03",
        "section": "listening",
        "subsection": "listening.passages",
        "title": "Second-Life Batteries for Grid Storage",
        "difficulty": 425,
        "error_tags": ["detail_recall", "distractor_trap"],
        "payload": {
            "id": "pool-lp-03",
            "title": "Second-Life Batteries for Grid Storage",
            "script": (
                "When an electric vehicle battery drops below eighty percent of its original capacity, drivers typically replace it to preserve driving range. "
                "Rather than shredding those retired packs immediately for raw metals, energy startups are wiring them into stationary storage cabinets beside solar farms. "
                "For a power grid, weight and compact size do not matter nearly as much as predictable evening discharge. "
                "Analysts estimate that giving EV batteries a five-to-eight-year second life can cut renewable storage costs by nearly thirty percent while delaying recycling pressure."
            ),
            "questions": [
                {
                    "number": 916,
                    "stem": "When are electric vehicle batteries typically retired from cars?",
                    "options": {
                        "A": "When they can no longer hold any charge.",
                        "B": "When capacity falls below eighty percent.",
                        "C": "After exactly three years of driving.",
                        "D": "Whenever solar farm demand increases.",
                    },
                    "answer": "B",
                    "explanation": "Drivers typically replace EV batteries once they drop below 80% of original capacity.",
                },
                {
                    "number": 917,
                    "stem": "Why are retired EV batteries still suitable for power grids?",
                    "options": {
                        "A": "Stationary grids do not depend heavily on low weight or compact size.",
                        "B": "Solar farms recharge them back to 100% original capacity.",
                        "C": "Grid storage requires zero temperature regulation.",
                        "D": "Recycling metals from batteries is currently illegal.",
                    },
                    "answer": "A",
                    "explanation": "Weight and compact size matter far less for a stationary grid than predictable evening discharge.",
                },
                {
                    "number": 918,
                    "stem": "By roughly how much can second-life batteries lower renewable storage costs?",
                    "options": {
                        "A": "Around 10 percent.",
                        "B": "Nearly 30 percent.",
                        "C": "Over 60 percent.",
                        "D": "Exactly 80 percent.",
                    },
                    "answer": "B",
                    "explanation": "Analysts estimate second-life packs can cut renewable storage costs by nearly thirty percent.",
                },
            ],
        },
    },
    # ==================== LISTENING: LECTURES ====================
    {
        "id": "pool-ll-01",
        "section": "listening",
        "subsection": "listening.lectures",
        "title": "Behavioral Economics: Why Choice Overload Paralyzes Buyers",
        "difficulty": 425,
        "error_tags": ["contrast_signpost", "distractor_trap"],
        "payload": {
            "id": "pool-ll-01",
            "title": "Behavioral Economics: Why Choice Overload Paralyzes Buyers",
            "script": (
                "Classical economics long assumed that giving consumers more options always raises satisfaction. "
                "However, a landmark field experiment at an upscale grocery store challenged that assumption dramatically. "
                "Shoppers were shown either a display of twenty-four fruit jams or a compact display of just six varieties. "
                "Admittedly, the larger table attracted more passersby to stop and taste samples. "
                "Crucially, however, thirty percent of shoppers at the six-jam table bought a jar, compared with only three percent at the twenty-four-jam display. "
                "Psychologists explain that excessive options trigger fear of regret—when people worry they might miss a slightly better choice, they often walk away buying nothing at all. "
                "In digital platforms today, smart curation therefore outperforms endless scrolling catalogs."
            ),
            "questions": [
                {
                    "number": 919,
                    "stem": "What did classical economics traditionally assume about consumer choice?",
                    "options": {
                        "A": "More options consistently increase satisfaction.",
                        "B": "Six options represent the natural maximum.",
                        "C": "Shoppers prefer tasting samples over purchasing.",
                        "D": "Digital catalogs reduce buyer regret.",
                    },
                    "answer": "A",
                    "explanation": "The lecture opens by stating classical economics assumed more options always raise satisfaction.",
                },
                {
                    "number": 920,
                    "stem": "What was the crucial contrast in actual purchases during the jam experiment?",
                    "options": {
                        "A": "The 24-jam display sold ten times more jars.",
                        "B": "Both displays produced identical purchase rates.",
                        "C": "30% bought from the 6-jam table versus only 3% from the 24-jam table.",
                        "D": "Shoppers ignored the 6-jam table completely.",
                    },
                    "answer": "C",
                    "explanation": "Immediately after 'Crucially, however', the speaker contrasts 30% vs. 3% purchase rates.",
                },
                {
                    "number": 921,
                    "stem": "According to psychologists, why do excessive options often lead to zero purchase?",
                    "options": {
                        "A": "Prices are usually higher on large displays.",
                        "B": "Fear of regret makes buyers hesitate and walk away.",
                        "C": "Stores run out of popular flavors too quickly.",
                        "D": "Consumers distrust curated recommendations.",
                    },
                    "answer": "B",
                    "explanation": "Excessive options trigger fear of regret, causing shoppers to walk away buying nothing.",
                },
            ],
        },
    },
    {
        "id": "pool-ll-02",
        "section": "listening",
        "subsection": "listening.lectures",
        "title": "Biomimicry in High-Speed Train Aerodynamics",
        "difficulty": 500,
        "error_tags": ["contrast_signpost", "inference"],
        "payload": {
            "id": "pool-ll-02",
            "title": "Biomimicry in High-Speed Train Aerodynamics",
            "script": (
                "When engineers pushed bullet trains past 300 kilometers per hour in the 1990s, they hit an unexpected acoustic barrier. "
                "Every time a blunt-nosed train entered a narrow mountain tunnel, it compressed air ahead of it like a piston, creating a sonic boom audible half a kilometer away. "
                "Conventional noise walls around tunnel exits proved prohibitively expensive. "
                "In contrast, the chief aerodynamicist—an avid birdwatcher—studied how a kingfisher dives from low-density air into dense water with barely a splash. "
                "By reshaping the train's front nose into a 15-meter kingfisher-beak profile, the team eliminated tunnel booms, cut electricity consumption by fifteen percent, and raised cruising speed by ten percent simultaneously."
            ),
            "questions": [
                {
                    "number": 922,
                    "stem": "What caused the loud boom when early bullet trains entered tunnels?",
                    "options": {
                        "A": "Friction between steel wheels and wet rails.",
                        "B": "Compressed air pushed ahead of the blunt nose like a piston.",
                        "C": "Echoes from overhead power cables.",
                        "D": "Poorly insulated passenger windows.",
                    },
                    "answer": "B",
                    "explanation": "A blunt-nosed train compressed air ahead of it like a piston inside narrow tunnels.",
                },
                {
                    "number": 923,
                    "stem": "Why did engineers abandon conventional noise walls around tunnel exits?",
                    "options": {
                        "A": "They blocked daylight for train drivers.",
                        "B": "They were prohibitively expensive.",
                        "C": "They slowed trains below 200 km/h.",
                        "D": "They violated wildlife protection rules.",
                    },
                    "answer": "B",
                    "explanation": "The lecture explicitly states conventional noise walls proved prohibitively expensive.",
                },
                {
                    "number": 924,
                    "stem": "Besides stopping tunnel booms, what bonus gain did the kingfisher nose deliver?",
                    "options": {
                        "A": "15% lower electricity use and 10% higher cruising speed.",
                        "B": "Doubled passenger seating capacity.",
                        "C": "Zero maintenance for ten years.",
                        "D": "Shorter station platforms.",
                    },
                    "answer": "A",
                    "explanation": "The redesigned nose cut electricity consumption by 15% and raised cruising speed by 10%.",
                },
            ],
        },
    },
    {
        "id": "pool-ll-03",
        "section": "listening",
        "subsection": "listening.lectures",
        "title": "Sleep Spindles and Overnight Skill Consolidation",
        "difficulty": 500,
        "error_tags": ["contrast_signpost", "detail_recall"],
        "payload": {
            "id": "pool-ll-03",
            "title": "Sleep Spindles and Overnight Skill Consolidation",
            "script": (
                "Many students treat pulling an all-nighter before an exam as a badge of dedication. "
                "Neuroscience, however, reveals that staying awake after studying sabotages the very neural circuits you just worked to build. "
                "During Stage 2 non-REM sleep, the brain generates brief bursts of electrical activity called sleep spindles. "
                "Rather than simply resting, these spindles actively transfer fragile short-term memories from the hippocampus to long-term cortical storage. "
                "In a motor-and-vocabulary study, participants who slept eight hours after evening practice improved accuracy by twenty percent the next morning without any extra review, whereas sleep-deprived peers actually lost ground."
            ),
            "questions": [
                {
                    "number": 925,
                    "stem": "What is the role of sleep spindles during Stage 2 non-REM sleep?",
                    "options": {
                        "A": "They erase outdated memories to save energy.",
                        "B": "They transfer short-term memories into long-term cortical storage.",
                        "C": "They regulate heart rate during vivid dreams.",
                        "D": "They replace the need for daytime study.",
                    },
                    "answer": "B",
                    "explanation": "After 'Rather than simply resting', the speaker explains spindles transfer memories to long-term cortical storage.",
                },
                {
                    "number": 926,
                    "stem": "How did participants who slept eight hours perform the next morning?",
                    "options": {
                        "A": "They improved accuracy by 20% with no extra review.",
                        "B": "They needed an extra hour of cramming to match baseline.",
                        "C": "They forgot half of the vocabulary list.",
                        "D": "They performed the same as sleep-deprived peers.",
                    },
                    "answer": "A",
                    "explanation": "Well-rested participants improved accuracy by 20% without any extra review.",
                },
                {
                    "number": 927,
                    "stem": "What is the lecturer's main critique of pulling an all-nighter?",
                    "options": {
                        "A": "It only helps with mathematics exams.",
                        "B": "It sabotages overnight consolidation of what you studied.",
                        "C": "It increases campus electricity usage.",
                        "D": "It causes permanent hippocampus damage.",
                    },
                    "answer": "B",
                    "explanation": "Staying awake after studying sabotages the neural circuits built during study.",
                },
            ],
        },
    },
    # ==================== READING A: BANKED CLOZE ====================
    {
        "id": "pool-ra-01",
        "section": "reading",
        "subsection": "reading_a_banked_cloze",
        "title": "Digital Minimalism on University Campuses",
        "difficulty": 425,
        "error_tags": ["pos_collocation", "vocab_context"],
        "payload": {
            "id": "pool-ra-01",
            "title": "Digital Minimalism on University Campuses",
            "passage": (
                "Smartphone notifications promise instant connection, yet constant alerts frequently [931] deep academic reading. "
                "A growing number of university clubs now promote 'digital minimalism'—an intentional habit of keeping only tools that genuinely [932] a student's goals. "
                "During a four-week campus trial, volunteers silenced non-essential apps and tracked their study sessions. "
                "Although many feared feeling socially [933] during the first few days, nearly all reported sharper concentration by week two. "
                "Participants completed weekly assignments significantly faster and experienced a [934] drop in bedtime anxiety. "
                "Researchers emphasize that the goal is not rejecting technology altogether, but rather restoring conscious [935] over attention."
            ),
            "word_bank": {
                "A": "fragment",
                "B": "serve",
                "C": "isolated",
                "D": "measurable",
                "E": "control",
                "F": "abundant",
                "G": "hesitate",
                "H": "strictly",
            },
            "questions": [
                {"number": 931, "answer": "A", "word": "fragment", "explanation": "Verb needed after 'frequently': alerts fragment (break up) deep reading."},
                {"number": 932, "answer": "B", "word": "serve", "explanation": "Transitive verb collocating with 'goals': tools that genuinely serve a student's goals."},
                {"number": 933, "answer": "C", "word": "isolated", "explanation": "Adjective after 'feeling socially': socially isolated."},
                {"number": 934, "answer": "D", "word": "measurable", "explanation": "Adjective modifying 'drop': a measurable drop in anxiety."},
                {"number": 935, "answer": "E", "word": "control", "explanation": "Noun after 'conscious' + 'over': conscious control over attention."},
            ],
        },
    },
    {
        "id": "pool-ra-02",
        "section": "reading",
        "subsection": "reading_a_banked_cloze",
        "title": "Community Seed Libraries and Crop Resilience",
        "difficulty": 500,
        "error_tags": ["pos_collocation", "vocab_context"],
        "payload": {
            "id": "pool-ra-02",
            "title": "Community Seed Libraries and Crop Resilience",
            "passage": (
                "Modern industrial agriculture relies heavily on a narrow set of uniform crop varieties, leaving harvests [936] to sudden heatwaves and pests. "
                "To counter this risk, public libraries in several regions have launched seed-lending programs that [937] heirloom vegetables adapted to local soils. "
                "Gardeners borrow packets in spring and return fresh seeds after harvest, gradually building a [938] regional archive. "
                "Botanists note that genetic diversity acts as an ecological insurance policy: when one strain struggles, another may still [939]. "
                "Equally important, sharing seeds revives practical agricultural knowledge across generations, turning urban residents into active [940] of biodiversity."
            ),
            "word_bank": {
                "A": "vulnerable",
                "B": "preserve",
                "C": "resilient",
                "D": "thrive",
                "E": "stewards",
                "F": "temporary",
                "G": "neglect",
                "H": "briefly",
            },
            "questions": [
                {"number": 936, "answer": "A", "word": "vulnerable", "explanation": "'leaving harvests vulnerable to...' is the exact CET-6 adjective + preposition collocation."},
                {"number": 937, "answer": "B", "word": "preserve", "explanation": "Plural verb matching 'programs that preserve heirloom vegetables'."},
                {"number": 938, "answer": "C", "word": "resilient", "explanation": "Adjective modifying 'regional archive': a resilient regional archive."},
                {"number": 939, "answer": "D", "word": "thrive", "explanation": "Base verb after 'may still' contrasting with 'struggles': another may still thrive."},
                {"number": 940, "answer": "E", "word": "stewards", "explanation": "Plural noun after 'active' + 'of biodiversity': active stewards of biodiversity."},
            ],
        },
    },
    {
        "id": "pool-ra-03",
        "section": "reading",
        "subsection": "reading_a_banked_cloze",
        "title": "Acoustic Design in Open-Plan Classrooms",
        "difficulty": 425,
        "error_tags": ["pos_collocation", "vocab_context"],
        "payload": {
            "id": "pool-ra-03",
            "title": "Acoustic Design in Open-Plan Classrooms",
            "passage": (
                "Architects often praise glass-walled, open-plan teaching buildings for encouraging spontaneous collaboration, yet poor acoustics can quietly [941] learning outcomes. "
                "Hard concrete ceilings reflect voices across rooms, forcing instructors to [942] their voices and tiring listeners quickly. "
                "Fortunately, retrofitting existing halls does not require [943] structural renovations. "
                "Installing recycled-felt ceiling baffles and carpeted study corners can [944] background reverberation by more than half. "
                "When speech clarity improves, students—especially non-native listeners—retain complex explanations with noticeably less mental [945]."
            ),
            "word_bank": {
                "A": "undermine",
                "B": "strain",
                "C": "costly",
                "D": "absorb",
                "E": "fatigue",
                "F": "celebrate",
                "G": "narrowly",
                "H": "portable",
            },
            "questions": [
                {"number": 941, "answer": "A", "word": "undermine", "explanation": "Verb after 'can quietly': poor acoustics can quietly undermine learning outcomes."},
                {"number": 942, "answer": "B", "word": "strain", "explanation": "Verb collocation: 'strain their voices'."},
                {"number": 943, "answer": "C", "word": "costly", "explanation": "Adjective modifying 'structural renovations'."},
                {"number": 944, "answer": "D", "word": "absorb", "explanation": "Verb matching acoustic baffles: absorb background reverberation."},
                {"number": 945, "answer": "E", "word": "fatigue", "explanation": "Uncountable noun collocating with 'mental': mental fatigue."},
            ],
        },
    },
    # ==================== READING B: PARAGRAPH MATCHING ====================
    {
        "id": "pool-rb-01",
        "section": "reading",
        "subsection": "reading_b_matching",
        "title": "How Public Transit Apps Reshape Commuter Habits",
        "difficulty": 425,
        "error_tags": ["keyword_scanning", "paraphrase_match"],
        "payload": {
            "id": "pool-rb-01",
            "title": "How Public Transit Apps Reshape Commuter Habits",
            "paragraphs": [
                {"label": "A", "text": "Uncertainty—not actual travel duration—is the number-one reason commuters abandon buses for private cars. Waiting ten minutes without knowing when a bus will arrive feels nearly twice as long as a predictable ten-minute wait."},
                {"label": "B", "text": "Real-time GPS feeds transformed that psychology overnight. When transit agencies opened live vehicle locations to mobile apps, ridership on previously unreliable suburban routes climbed by up to 14 percent within a year."},
                {"label": "C", "text": "Modern multimodal apps now combine subway schedules, shared bikes, and walking shortcuts into one seamless itinerary, helping students shave 15 minutes off cross-city trips."},
                {"label": "D", "text": "Still, digital convenience carries an equity gap: elderly passengers and low-income workers without data plans still rely on physical countdown screens at bus shelters."},
                {"label": "E", "text": "Leading transit authorities therefore pair open app APIs with solar-powered e-ink displays at every stop, ensuring real-time clarity reaches every rider."},
            ],
            "questions": [
                {"number": 946, "statement": "Not knowing when a bus will show up makes waiting feel far longer than it really is.", "answer": "A", "explanation": "Paragraph A states an uncertain 10-minute wait feels nearly twice as long as a predictable one."},
                {"number": 947, "statement": "Combining bicycles, subways, and walking paths in one app reduces cross-city commute time.", "answer": "C", "explanation": "Paragraph C describes multimodal itineraries shaving 15 minutes off cross-city trips."},
                {"number": 948, "statement": "Some passengers cannot benefit from mobile-only schedules due to limited data access.", "answer": "D", "explanation": "Paragraph D highlights the equity gap for elderly and low-income riders without data plans."},
                {"number": 949, "statement": "Solar e-ink boards at bus stops help bridge the gap between smartphone users and offline riders.", "answer": "E", "explanation": "Paragraph E explains pairing open APIs with solar-powered e-ink displays at every stop."},
            ],
        },
    },
    {
        "id": "pool-rb-02",
        "section": "reading",
        "subsection": "reading_b_matching",
        "title": "The Rise of Campus Repair Cafes",
        "difficulty": 500,
        "error_tags": ["keyword_scanning", "paraphrase_match"],
        "payload": {
            "id": "pool-rb-02",
            "title": "The Rise of Campus Repair Cafes",
            "paragraphs": [
                {"label": "A", "text": "Every graduation season, university dormitories discard tons of slightly damaged kettles, desk lamps, and backpacks simply because replacing them seems faster than fixing them."},
                {"label": "B", "text": "Campus 'repair cafes' flip that habit by pairing engineering volunteers with students who bring broken gadgets to a Saturday workshop stocked with soldering irons and spare screws."},
                {"label": "C", "text": "Crucially, volunteers do not merely fix items behind a counter; owners sit beside them to learn basic troubleshooting so they gain confidence for future repairs."},
                {"label": "D", "text": "One obstacle is proprietary hardware: glued laptop batteries and specialized fasteners often prevent safe disassembly without manufacturer schematics."},
                {"label": "E", "text": "Advocacy groups are now pushing 'right-to-repair' procurement standards so universities favor modular electronics with accessible spare parts."},
            ],
            "questions": [
                {"number": 950, "statement": "Students learn hands-on troubleshooting alongside volunteers rather than dropping items off.", "answer": "C", "explanation": "Paragraph C emphasizes owners sit beside volunteers to learn basic troubleshooting."},
                {"number": 951, "statement": "Glued components and unusual screws frequently make safe DIY repairs difficult.", "answer": "D", "explanation": "Paragraph D cites glued laptop batteries and specialized fasteners as an obstacle."},
                {"number": 952, "statement": "Large amounts of usable dorm appliances are thrown away each year at graduation.", "answer": "A", "explanation": "Paragraph A describes tons of slightly damaged kettles and lamps discarded every graduation season."},
                {"number": 953, "statement": "Universities are being urged to buy modular devices whose parts are easy to replace.", "answer": "E", "explanation": "Paragraph E covers right-to-repair procurement standards favoring modular electronics."},
            ],
        },
    },
    {
        "id": "pool-rb-03",
        "section": "reading",
        "subsection": "reading_b_matching",
        "title": "Why Bilingual Brains Excel at Task Switching",
        "difficulty": 425,
        "error_tags": ["keyword_scanning", "paraphrase_match"],
        "payload": {
            "id": "pool-rb-03",
            "title": "Why Bilingual Brains Excel at Task Switching",
            "paragraphs": [
                {"label": "A", "text": "Early twentieth-century educators worried that learning two languages simultaneously would confuse children and delay vocabulary growth."},
                {"label": "B", "text": "Brain imaging studies over the past two decades have overturned that myth: even when a bilingual person speaks only one language, both linguistic systems remain subtly active."},
                {"label": "C", "text": "Continuously selecting the right word while suppressing the competing language exercises the prefrontal cortex—the same region responsible for shifting between complex rules."},
                {"label": "D", "text": "In classroom experiments, fluent bilinguals adapt faster when puzzle rules suddenly change mid-task, showing lower 'switching cost' in reaction time."},
                {"label": "E", "text": "Even adult university learners who practice active code-switching for twenty minutes a day show measurable gains in selective attention within one semester."},
            ],
            "questions": [
                {"number": 954, "statement": "Educators once mistakenly feared that bilingualism would slow children's language development.", "answer": "A", "explanation": "Paragraph A describes early 20th-century fears of confusion and delayed vocabulary."},
                {"number": 955, "statement": "Filtering out the non-active language trains the brain region used for rule-switching.", "answer": "C", "explanation": "Paragraph C links suppressing the competing language to exercising the prefrontal cortex."},
                {"number": 956, "statement": "Adult college students can also improve selective attention through brief daily language switching.", "answer": "E", "explanation": "Paragraph E notes measurable attention gains within one semester from 20 minutes daily."},
                {"number": 957, "statement": "Neuroimaging shows both languages stay partially active even during single-language speech.", "answer": "B", "explanation": "Paragraph B reports both linguistic systems remain subtly active."},
            ],
        },
    },
    # ==================== READING C: CAREFUL READING ====================
    {
        "id": "pool-rc-01",
        "section": "reading",
        "subsection": "reading_c_careful",
        "title": "The Paradox of Automated Resume Screening",
        "difficulty": 425,
        "error_tags": ["inference", "distractor_trap"],
        "payload": {
            "id": "pool-rc-01",
            "title": "The Paradox of Automated Resume Screening",
            "passage": (
                "Faced with thousands of graduate applications per role, large employers increasingly rely on automated resume-screening software to shortlist candidates within seconds. "
                "Supporters argue that algorithmic filters remove human fatigue and judge every applicant by consistent keyword criteria. "
                "Yet labor economists warn that overly rigid filters often reward resume formatting tricks over genuine problem-solving ability.\n\n"
                "In a 2025 audit of forty hiring pipelines, qualified university graduates who described internships in plain language were rejected at twice the rate of peers who mirrored exact jargon from job postings. "
                "Worse, models trained on historical hiring records inadvertently penalized career switchers and interdisciplinary majors whose paths looked unfamiliar. "
                "Forward-looking HR teams are now pairing lightweight screening with structured work-sample tests, ensuring technology narrows the stack without filtering out unconventional talent."
            ),
            "questions": [
                {
                    "number": 961,
                    "stem": "Why do supporters favor automated resume-screening software?",
                    "options": {
                        "A": "It eliminates the need for final interviews.",
                        "B": "It avoids human fatigue and applies consistent criteria.",
                        "C": "It guarantees higher retention among new hires.",
                        "D": "It automatically rewrites poorly formatted resumes.",
                    },
                    "answer": "B",
                    "explanation": "Paragraph 1 states supporters argue algorithmic filters remove human fatigue and apply consistent keyword criteria.",
                },
                {
                    "number": 962,
                    "stem": "What did the 2025 audit reveal about plain-language resumes?",
                    "options": {
                        "A": "They were rejected twice as often as jargon-matched resumes.",
                        "B": "They outperformed keyword-heavy resumes in every industry.",
                        "C": "They were only accepted for interdisciplinary majors.",
                        "D": "They took longer for software to parse.",
                    },
                    "answer": "A",
                    "explanation": "Paragraph 2 explicitly notes plain-language applicants were rejected at twice the rate of jargon-mirroring peers.",
                },
                {
                    "number": 963,
                    "stem": "Why did historical training data disadvantage interdisciplinary majors?",
                    "options": {
                        "A": "Their GPAs were systematically lower.",
                        "B": "Their non-traditional backgrounds looked unfamiliar to the model.",
                        "C": "They rarely submitted cover letters.",
                        "D": "HR teams manually excluded them.",
                    },
                    "answer": "B",
                    "explanation": "Models trained on past records penalized paths that looked unfamiliar.",
                },
                {
                    "number": 964,
                    "stem": "How are progressive HR teams fixing this limitation?",
                    "options": {
                        "A": "Banning all digital recruiting tools.",
                        "B": "Pairing light screening with structured work-sample tests.",
                        "C": "Accepting resumes only from partner universities.",
                        "D": "Increasing the required keyword density.",
                    },
                    "answer": "B",
                    "explanation": "The final sentence highlights pairing lightweight screening with structured work-sample tests.",
                },
            ],
        },
    },
    {
        "id": "pool-rc-02",
        "section": "reading",
        "subsection": "reading_c_careful",
        "title": "Why Nighttime Artificial Light Disrupts Pollination",
        "difficulty": 500,
        "error_tags": ["inference", "author_attitude"],
        "payload": {
            "id": "pool-rc-02",
            "title": "Why Nighttime Artificial Light Disrupts Pollination",
            "passage": (
                "For decades, ecologists focused almost exclusively on daytime bees when measuring pollination decline. "
                "Recent field studies, however, show that nocturnal moths visit a remarkably wide network of wildflowers and orchard crops after sunset—and artificial street lighting is quietly severing that link. "
                "Under bright white LED streetlamps, nocturnal pollinator visits dropped by more than sixty percent compared with dark control meadows.\n\n"
                "Surprisingly, the ripple effect extended into daylight hours: flowers left unpollinated at night produced fewer fruits overall, reducing nectar availability for daytime bees the following season. "
                "The encouraging news is that mitigation does not require plunging towns into darkness. "
                "Shielded downward fixtures and warm amber spectra cut insect disruption sharply while keeping sidewalks equally safe for pedestrians."
            ),
            "questions": [
                {
                    "number": 965,
                    "stem": "What blind spot existed in earlier pollination research?",
                    "options": {
                        "A": "Researchers overestimated daytime bee populations.",
                        "B": "Studies focused almost exclusively on daytime pollinators, overlooking moths.",
                        "C": "Orchard crops were excluded from ecological surveys.",
                        "D": "LED lamps were not yet used in rural towns.",
                    },
                    "answer": "B",
                    "explanation": "Paragraph 1 contrasts decades of daytime-bee focus with the overlooked role of nocturnal moths.",
                },
                {
                    "number": 966,
                    "stem": "How did nighttime light pollution indirectly affect daytime bees?",
                    "options": {
                        "A": "Bright lamps kept bees awake overnight.",
                        "B": "Fewer night-pollinated flowers reduced next-season nectar supply.",
                        "C": "Moths began competing with bees during daylight.",
                        "D": "LED heat dried out meadow soil.",
                    },
                    "answer": "B",
                    "explanation": "Paragraph 2 explains unpollinated flowers produced fewer fruits and reduced nectar availability the following season.",
                },
                {
                    "number": 967,
                    "stem": "What practical solution does the author endorse?",
                    "options": {
                        "A": "Turning off all streetlights after 9 p.m.",
                        "B": "Using shielded downward fixtures with warm amber light.",
                        "C": "Replacing wildflowers with self-pollinating grass.",
                        "D": "Moving orchards far away from towns.",
                    },
                    "answer": "B",
                    "explanation": "The final sentence endorses shielded downward fixtures and warm amber spectra.",
                },
                {
                    "number": 968,
                    "stem": "What is the author's tone toward solving light-induced pollination loss?",
                    "options": {
                        "A": "Cautiously optimistic.",
                        "B": "Deeply skeptical.",
                        "C": "Indifferent.",
                        "D": "Alarmist and hopeless.",
                    },
                    "answer": "A",
                    "explanation": "Phrases like 'The encouraging news is...' and practical low-cost fixes show cautious optimism.",
                },
            ],
        },
    },
    {
        "id": "pool-rc-03",
        "section": "reading",
        "subsection": "reading_c_careful",
        "title": "Slow Tourism and Local Cultural Preservation",
        "difficulty": 425,
        "error_tags": ["detail_recall", "main_idea"],
        "payload": {
            "id": "pool-rc-03",
            "title": "Slow Tourism and Local Cultural Preservation",
            "passage": (
                "Check-list sightseeing—rushing through five landmarks in a single afternoon for social-media photos—has strained historic towns across the globe. "
                "Day-trippers crowd narrow alleys and drive up commercial rents while spending relatively little at family-run guesthouses or craft workshops. "
                "In response, several heritage destinations are promoting 'slow tourism,' encouraging visitors to stay three or more nights in one neighborhood.\n\n"
                "Economic tracking in two coastal heritage towns revealed that longer-stay travelers generated nearly twice the local income per visitor-day as one-day tour buses, because they dined at neighborhood kitchens and enrolled in local cooking or pottery classes. "
                "Beyond revenue, slower itineraries allow residents to remain proud hosts rather than overwhelmed bystanders."
            ),
            "questions": [
                {
                    "number": 969,
                    "stem": "What problem is associated with rushed day-trip sightseeing?",
                    "options": {
                        "A": "It lowers real-estate prices in historic centers.",
                        "B": "It crowds streets while bringing limited spending to local family businesses.",
                        "C": "It discourages young people from using social media.",
                        "D": "It forces museums to extend winter closures.",
                    },
                    "answer": "B",
                    "explanation": "Paragraph 1 notes day-trippers crowd alleys and raise rents while spending little at family-run guesthouses or workshops.",
                },
                {
                    "number": 970,
                    "stem": "Why did longer-stay travelers generate nearly double the local income per day?",
                    "options": {
                        "A": "They paid higher highway tolls.",
                        "B": "They ate at local kitchens and joined craft or cooking classes.",
                        "C": "They stayed exclusively in international hotel chains.",
                        "D": "They purchased bulk souvenirs for tour operators.",
                    },
                    "answer": "B",
                    "explanation": "Paragraph 2 attributes the higher local income to dining at neighborhood kitchens and enrolling in local classes.",
                },
                {
                    "number": 971,
                    "stem": "What non-financial benefit of slow tourism is mentioned?",
                    "options": {
                        "A": "Faster public transit construction.",
                        "B": "Residents feel like proud hosts instead of overwhelmed bystanders.",
                        "C": "Elimination of seasonal weather changes.",
                        "D": "Lower museum admission fees.",
                    },
                    "answer": "B",
                    "explanation": "The final sentence highlights residents remaining proud hosts rather than overwhelmed bystanders.",
                },
                {
                    "number": 972,
                    "stem": "What is the main idea of the passage?",
                    "options": {
                        "A": "Social media has permanently ruined historic architecture.",
                        "B": "Encouraging longer, deeper stays benefits both local economies and heritage communities.",
                        "C": "Tour buses should be banned from all coastal towns.",
                        "D": "Pottery classes are the most profitable tourist attraction.",
                    },
                    "answer": "B",
                    "explanation": "Both paragraphs show how slow tourism outperforms rushed day-trips economically and culturally.",
                },
            ],
        },
    },
    # ==================== WRITING ====================
    {
        "id": "pool-wr-01",
        "section": "writing",
        "subsection": "writing",
        "title": "AI Study Assistants: Support Tool vs. Independent Thinking",
        "difficulty": 425,
        "error_tags": ["cohesion", "word_count_target"],
        "payload": {
            "id": "pool-wr-01",
            "title": "AI Study Assistants: Support Tool vs. Independent Thinking",
            "prompt": (
                "Directions: For this part, you are allowed 30 minutes to write an essay on the importance of "
                "maintaining independent critical thinking while using AI study assistants in university courses. "
                "You should write at least 150 words but no more than 200 words."
            ),
        },
    },
    {
        "id": "pool-wr-02",
        "section": "writing",
        "subsection": "writing",
        "title": "Lifelong Learning in a Fast-Changing Job Market",
        "difficulty": 500,
        "error_tags": ["cohesion", "lexical_upgrade"],
        "payload": {
            "id": "pool-wr-02",
            "title": "Lifelong Learning in a Fast-Changing Job Market",
            "prompt": (
                "Directions: For this part, you are allowed 30 minutes to write an essay discussing why "
                "university graduates must treat graduation as the beginning—not the end—of lifelong learning "
                "in an era of rapid industrial transformation. Write 150–200 words."
            ),
        },
    },
    {
        "id": "pool-wr-03",
        "section": "writing",
        "subsection": "writing",
        "title": "Balancing Academic Pressure and Physical Exercise",
        "difficulty": 425,
        "error_tags": ["cohesion", "word_count_target"],
        "payload": {
            "id": "pool-wr-03",
            "title": "Balancing Academic Pressure and Physical Exercise",
            "prompt": (
                "Directions: For this part, you are allowed 30 minutes to write an essay commenting on why "
                "regular physical exercise improves rather than competes with academic productivity among "
                "college students. You should write at least 150 words but no more than 200 words."
            ),
        },
    },
    # ==================== TRANSLATION ====================
    {
        "id": "pool-tr-01",
        "section": "translation",
        "subsection": "translation",
        "title": "China's High-Speed Rail Network & Regional Integration",
        "difficulty": 425,
        "error_tags": ["clause_structure", "lexical_upgrade"],
        "payload": {
            "id": "pool-tr-01",
            "title": "China's High-Speed Rail Network & Regional Integration",
            "source_chinese": (
                "近年来，中国建成了世界上规模最大的高速铁路网，大大缩短了主要城市之间的通行时间。"
                "高铁不仅让人们的日常出行更加便捷舒适，还促进了区域之间的经济合作与文化交流。"
                "随着智能调度和绿色节能技术的广泛应用，中国高铁正不断提升运行效率，为可持续发展作出重要贡献。"
            ),
            "reference_english": (
                "In recent years, China has built the world's largest high-speed railway network, dramatically shortening travel time between major cities. "
                "High-speed rail not only makes daily travel more convenient and comfortable, but also promotes economic cooperation and cultural exchange across regions. "
                "With the wide application of smart dispatching and green energy-saving technologies, China's high-speed rail continues to improve operational efficiency and make important contributions to sustainable development."
            ),
        },
    },
    {
        "id": "pool-tr-02",
        "section": "translation",
        "subsection": "translation",
        "title": "Digital Museums and Traditional Cultural Heritage",
        "difficulty": 500,
        "error_tags": ["clause_structure", "collocation"],
        "payload": {
            "id": "pool-tr-02",
            "title": "Digital Museums and Traditional Cultural Heritage",
            "source_chinese": (
                "如今，越来越多的中国博物馆借助虚拟现实和高清扫描技术，将珍贵文物搬上了云端。"
                "公众足不出户，就可以在手机或电脑上近距离欣赏古代书画与青铜器的精细纹饰。"
                "这种数字化呈现方式不仅有效保护了脆弱的文化遗产，也吸引了大批年轻人主动了解中华优秀传统文化。"
            ),
            "reference_english": (
                "Today, a growing number of Chinese museums are leveraging virtual reality and high-definition scanning technologies to bring precious cultural relics onto the cloud. "
                "Without leaving home, the public can closely appreciate the intricate details of ancient calligraphy, paintings, and bronze ware on smartphones or computers. "
                "This digital presentation not only effectively protects fragile cultural heritage, but also attracts large numbers of young people to actively explore fine traditional Chinese culture."
            ),
        },
    },
    {
        "id": "pool-tr-03",
        "section": "translation",
        "subsection": "translation",
        "title": "Community Public Reading Spaces in Chinese Cities",
        "difficulty": 425,
        "error_tags": ["clause_structure", "collocation"],
        "payload": {
            "id": "pool-tr-03",
            "title": "Community Public Reading Spaces in Chinese Cities",
            "source_chinese": (
                "近年来，中国许多城市在社区和公园周边建起了24小时城市书房，为居民提供免费、安静的阅读空间。"
                "这些书房虽然面积不大，却配备了自助借还设备和丰富的电子资源，深受上班族和大学生欢迎。"
                "便捷的公共阅读设施正在让全民阅读成为城市生活的新风尚。"
            ),
            "reference_english": (
                "In recent years, many Chinese cities have built 24-hour urban reading rooms around neighborhoods and parks, providing residents with free and quiet reading spaces. "
                "Although modest in size, these rooms are equipped with self-service borrowing machines and rich digital resources, making them popular among office workers and university students. "
                "Convenient public reading facilities are turning nationwide reading into a new trend in urban life."
            ),
        },
    },
]

POOL_BY_ID: Dict[str, Dict[str, Any]] = {item["id"]: item for item in PRACTICE_POOL}


def get_pool_item(item_id: str) -> Optional[Dict[str, Any]]:
    return POOL_BY_ID.get(item_id)


def get_pool_item_questions(item_id: str) -> Dict[str, Dict[str, Any]]:
    """Return objective question index for a pool item, matching grading._extract_exam_questions format."""
    item = POOL_BY_ID.get(item_id)
    if not item:
        return {}
    section = item["section"]
    subsection = item["subsection"]
    payload = item["payload"]
    index: Dict[str, Dict[str, Any]] = {}

    if section == "listening":
        for q in payload.get("questions", []):
            qnum = str(q["number"])
            index[qnum] = {
                "section": "listening",
                "subsection": subsection,
                "item_id": item_id,
                "item_title": payload.get("title", ""),
                "script": payload.get("script", ""),
                "stem": q.get("stem", ""),
                "options": q.get("options", {}),
                "answer": str(q.get("answer", "")).upper(),
                "explanation": q.get("explanation", ""),
            }
    elif subsection == "reading_a_banked_cloze":
        ra_text = payload.get("passage") or payload.get("text") or ""
        for q in payload.get("questions", []):
            qnum = str(q["number"])
            index[qnum] = {
                "section": "reading",
                "subsection": subsection,
                "stem": f"Banked Cloze #{qnum} ({q.get('word', '')})",
                "options": payload.get("word_bank", {}),
                "answer": str(q.get("answer", "")).upper(),
                "explanation": q.get("explanation", ""),
                "source_text": ra_text,
            }
    elif subsection == "reading_b_matching":
        opts = {p["label"]: p["label"] for p in payload.get("paragraphs", [])}
        para_map = {str(p.get("label", "")).upper(): str(p.get("text", "")) for p in payload.get("paragraphs", []) if isinstance(p, dict)}
        for q in payload.get("questions", []):
            qnum = str(q["number"])
            ans_label = str(q.get("answer", "")).upper()
            index[qnum] = {
                "section": "reading",
                "subsection": subsection,
                "stem": q.get("statement", ""),
                "options": opts,
                "answer": ans_label,
                "explanation": q.get("explanation", ""),
                "source_text": para_map.get(ans_label, ""),
                "paragraph_label": ans_label,
            }
    elif subsection == "reading_c_careful":
        rc_text = payload.get("text") or payload.get("passage") or ""
        for q in payload.get("questions", []):
            qnum = str(q["number"])
            index[qnum] = {
                "section": "reading",
                "subsection": subsection,
                "stem": q.get("stem", ""),
                "options": q.get("options", {}),
                "answer": str(q.get("answer", "")).upper(),
                "explanation": q.get("explanation", ""),
                "source_text": rc_text,
            }
    return index


def select_similar_practice_item(
    conn: sqlite3.Connection,
    user_id: str,
    section: str,
    subsection: str,
    difficulty_mode: str = "same",
    current_item_id: Optional[str] = None,
    exclude_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Pick the best unseen pool item matching section + subsection and optional difficulty/error focus."""
    norm_sub = _norm_subsection(section, subsection)
    candidates = [it for it in PRACTICE_POOL if it["subsection"] == norm_sub]
    if not candidates:
        raise ValueError(f"No practice pool items found for subsection '{norm_sub}'")

    # User's seen history (oldest first so cycling picks least-recently-seen)
    seen_rows = conn.execute(
        "SELECT item_id, seen_at FROM seen_practice_items WHERE user_id = ? AND subsection = ? ORDER BY seen_at ASC",
        (user_id, norm_sub),
    ).fetchall()
    seen_order = [r["item_id"] for r in seen_rows]
    seen_set = set(seen_order)
    excluded = set(exclude_ids or [])
    if current_item_id:
        excluded.add(current_item_id)

    # User's active mistake error tags for target_error mode
    err_rows = conn.execute(
        "SELECT error_type, COUNT(*) AS cnt FROM mistakes WHERE user_id = ? AND mastered = 0 GROUP BY error_type ORDER BY cnt DESC",
        (user_id,),
    ).fetchall()
    user_err_tags = {str(r["error_type"]).lower() for r in err_rows}

    def _score_candidate(it: Dict[str, Any]) -> tuple:
        is_unseen = 0 if it["id"] not in seen_set else 1
        is_current = 1 if it["id"] == current_item_id else 0
        is_excluded = 1 if it["id"] in excluded else 0
        diff = int(it.get("difficulty", 425))
        if difficulty_mode == "step_up":
            diff_penalty = 0 if diff >= 500 else 1
        elif difficulty_mode == "same":
            diff_penalty = 0 if diff <= 425 else 1
        else:
            # target_error: reward overlap with user's active mistake tags
            item_tags = {t.lower() for t in it.get("error_tags", [])}
            overlap = len(item_tags & user_err_tags)
            diff_penalty = -overlap
        seen_rank = seen_order.index(it["id"]) if it["id"] in seen_order else -1
        return (is_current, is_unseen, is_excluded, diff_penalty, seen_rank)

    ranked = sorted(candidates, key=_score_candidate)
    chosen = ranked[0]
    pool_cycled = chosen["id"] in seen_set

    now_iso = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO seen_practice_items (id, user_id, item_id, subsection, seen_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(user_id, item_id) DO UPDATE SET seen_at = excluded.seen_at
        """,
        (f"seen-{uuid.uuid4().hex[:10]}", user_id, chosen["id"], norm_sub, now_iso),
    )
    conn.commit()

    seen_set.add(chosen["id"])
    unseen_remaining = sum(1 for c in candidates if c["id"] not in seen_set)

    if difficulty_mode == "step_up":
        match_reason = f"Step-Up ({chosen['difficulty']}+) similar drill in {norm_sub}"
    elif difficulty_mode == "target_error":
        tags_str = ", ".join(chosen.get("error_tags", []))
        match_reason = f"Targeted error focus ({tags_str}) in {norm_sub}"
    else:
        match_reason = f"Same-level ({chosen['difficulty']}+) unseen similar drill in {norm_sub}"

    return {
        "item_id": chosen["id"],
        "exam_id": f"pool:{chosen['id']}",
        "section": chosen["section"],
        "subsection": chosen["subsection"],
        "title": chosen["title"],
        "difficulty": chosen["difficulty"],
        "error_tags": chosen["error_tags"],
        "match_reason": match_reason,
        "pool_size": len(candidates),
        "unseen_remaining": unseen_remaining,
        "pool_cycled": pool_cycled,
        "payload": chosen["payload"],
    }
