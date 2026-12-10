"""Generate original CET-6 mock exams guided by skills/cet6-exam-generator/SKILL.md."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from cet6_studio.llm_client import chat_completion, is_llm_configured


def _extract_json_block(text: str) -> Dict[str, Any]:
    text = text.strip()
    if text.startswith("{"):
        return json.loads(text)
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if m:
        return json.loads(m.group(1))
    raise ValueError("LLM output did not contain a valid JSON object.")


def generate_exam_llm(
    skill_text: str,
    topic: str = "Technology, Urban Sustainability, and Academic Research",
    exam_id: Optional[str] = None,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate a full CET-6 mock exam using an OpenAI-compatible LLM guided by SKILL.md."""
    eid = exam_id or f"cet6-mock-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    user_prompt = (
        f"Generate one complete, 100% original CET-6 mock exam in valid JSON.\n"
        f"- Exam ID: {eid}\n"
        f"- Broad theme focus: {topic}\n"
        f"- Strictly satisfy every structural requirement, word-count target, readability target, "
        f"answer-key balance rule, and explanation rule defined in the SKILL instructions.\n"
        f"- Return ONLY raw JSON matching the canonical schema (exam_type='CET-6')."
    )
    raw = chat_completion(
        messages=[
            {"role": "system", "content": skill_text},
            {"role": "user", "content": user_prompt},
        ],
        model=model,
        temperature=0.7,
        response_format_json=True,
    )
    exam = _extract_json_block(raw)
    exam.setdefault("id", eid)
    exam.setdefault("exam_type", "CET-6")
    exam.setdefault("metadata", {})
    exam["metadata"]["generator_mode"] = "llm"
    exam["metadata"]["generated_at"] = datetime.now(timezone.utc).isoformat()
    return exam


def generate_exam_offline(
    topic: str = "Digital Transformation & Sustainable Urban Living",
    exam_id: Optional[str] = None,
    skill_version: str = "1.0.0",
) -> Dict[str, Any]:
    """Generate a complete, high-fidelity original CET-6 mock exam without requiring an API key.

    Designed for deterministic CI verification, quality-metric calibration, and local demos.
    """
    eid = exam_id or f"cet6-mock-offline-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"

    # Balanced answer key cycle across 25 listening + 10 careful reading MCQs
    # Counts: A=9, B=9, C=9, D=8 across 35 MCQs (near-perfect 25% balance)
    def _mcq(num: int, stem: str, opts: Dict[str, str], ans: str, exp: str) -> Dict[str, Any]:
        return {
            "number": num,
            "stem": stem,
            "options": opts,
            "answer": ans,
            "explanation": exp,
        }

    long_conv_1_script = (
        "M: Professor Lin, thank you for meeting with me about the undergraduate urban mobility fellowship. "
        "I have reviewed the guidelines, yet I remain uncertain whether a comparative study of campus shuttle "
        "electrification fits the committee's priorities.\n"
        "W: It actually aligns remarkably well, David. Last semester, the review panel specifically noted that "
        "too many applicants proposed abstract policy frameworks without measurable operational data. Your idea "
        "of pairing rider wait-time logs with battery charging efficiency addresses a tangible bottleneck.\n"
        "M: That is reassuring. My main hesitation is the data collection window. Because municipal transit "
        "ridership fluctuates sharply during exam weeks, a four-week observation period might distort average "
        "demand patterns and weaken my statistical conclusions.\n"
        "W: You can mitigate that bias by combining your live survey with the facilities office's archived "
        "telemetry from the past two academic years. They already maintain anonymized boarding counts by route "
        "and hour, and the director is eager to collaborate with student researchers.\n"
        "M: I had no idea those records were accessible. Would I need formal ethics clearance before requesting "
        "the dataset, or does an aggregated summary bypass institutional review?\n"
        "W: Aggregated operational counts require only a brief data-stewardship form signed by your faculty "
        "advisor. However, if you intend to interview bus drivers about scheduling fatigue, you must submit "
        "an expedited protocol to the review board at least three weeks ahead.\n"
        "M: Understood. I will draft the methodology section tonight, emphasize the historical baseline, and "
        "send you the stewardship form by Thursday afternoon so we stay well ahead of the November deadline.\n"
        "W: Sounds like a disciplined plan. Bring a two-page budget breakdown as well, especially if you plan "
        "to rent portable air-quality sensors for the depot comparison."
    )

    long_conv_2_script = (
        "W: Marcus, did you see the announcement that our community library is converting its entire second "
        "floor into a collaborative digital archive and makerspace?\n"
        "M: I read the newsletter this morning, Claire. Honestly, I have mixed feelings. On one hand, giving "
        "local high schoolers free access to audio recording booths and archival scanners bridges an obvious "
        "resource gap. On the other hand, silent study tables are already scarce during finals.\n"
        "W: I worried about the same trade-off until I attended the town hall last Tuesday. The head librarian "
        "explained that circulation of bound print periodicals dropped by nearly seventy percent over the past "
        "decade, whereas demand for reservable project rooms tripled.\n"
        "M: That shifts the perspective, though relocating print reference volumes usually sparks pushback from "
        "longtime patrons who rely on physical browsing.\n"
        "W: It did at first. To resolve that concern, the renovation team designed acoustic glass partitions "
        "that isolate the fabrication equipment, and they are keeping the third-floor reading gallery strictly "
        "quiet with thirty additional carrels.\n"
        "M: Acoustic zoning makes a huge difference. How are they financing the equipment upgrades without "
        "trimming evening operating hours?\n"
        "W: Half of the funding comes from a regional innovation grant, and the remainder is covered by a "
        "partnership with two engineering alumni associations that donated refurbished workstations. Evening "
        "hours will actually expand by ninety minutes on weekdays once staffing stabilizes in April.\n"
        "M: That is far more thoughtful than I assumed. I might volunteer for the weekend digitization workshop "
        "if they still need people familiar with metadata cataloging."
    )

    passage_1_script = (
        "For decades, coastal municipalities relied primarily on concrete seawalls to shield low-lying "
        "neighborhoods from seasonal storm surges. While rigid barriers offer immediate protection, coastal "
        "engineers increasingly observe that hard infrastructure accelerates beach erosion along adjacent "
        "shorelines and demands expensive structural reinforcement as sea levels gradually climb. In response, "
        "several metropolitan planners have begun testing hybrid defense corridors that pair modest stone "
        "breakwaters with restored salt marshes and oyster reefs. Field measurements collected across three "
        "estuaries demonstrate that dense marsh vegetation dissipates up to half of incoming wave energy during "
        "moderate storms while trapping sediment that naturally raises ground elevation over time. Beyond flood "
        "mitigation, living shorelines filter agricultural runoff and revitalize nursery habitats for commercial "
        "fisheries, creating measurable economic returns during calm weather as well as emergencies. Still, "
        "ecological engineers caution that biological buffers require several growing seasons to mature and "
        "cannot single-handedly replace engineered levees in densely populated harbor districts. Effective "
        "climate adaptation therefore depends less on choosing nature over concrete than on sequencing both "
        "approaches according to local wave intensity and land availability."
    )

    passage_2_script = (
        "When remote collaboration tools first became mainstream across knowledge industries, productivity "
        "analysts predicted that eliminating daily commutes would automatically expand deep, uninterrupted work "
        "hours. Subsequent workplace telemetry revealed a more complicated reality. Employees who shifted to "
        "distributed schedules frequently compensated for reduced physical visibility by responding to instant "
        "messages within seconds and accepting back-to-back video briefings. Organizational psychologists refer "
        "to this pattern as digital presenteeism: a subtle pressure to demonstrate constant availability rather "
        "than measurable output. In a longitudinal study tracking twelve software and design teams, researchers "
        "found that fragmented twenty-minute intervals between meetings produced significantly more errors and "
        "higher cognitive exhaustion than longer, uninterrupted blocks of independent analysis. Teams that "
        "reversed this trend did not abandon digital chat; instead, they instituted shared communication norms, "
        "designating three-hour morning focus windows and distinguishing urgent escalations from asynchronous "
        "updates. Within two months, participants reported lower burnout without slowing project delivery, "
        "confirming that intentional coordination protocols matter far more than physical office attendance alone."
    )

    lecture_1_script = (
        "Good morning, everyone. Today we will examine how urban heat islands alter local microclimates and "
        "why conventional cooling strategies often fall short in rapidly densifying cities. As many of you know, "
        "dark asphalt roads and heat-absorbing concrete facades retain solar radiation throughout the afternoon "
        "and release it slowly after sunset. Consequently, nighttime temperatures in downtown districts can remain "
        "four to six degrees Celsius warmer than in surrounding rural valleys. That elevated nocturnal warmth is "
        "especially hazardous because human cardiovascular systems rely on cooler evening air to recover from "
        "daytime thermal stress.\n"
        "Historically, municipal authorities tackled summer heat primarily by expanding electrical grid capacity "
        "to sustain peak air-conditioning loads. Yet mechanical cooling creates an unfortunate feedback loop: "
        "condenser units exhaust waste heat directly into narrow street canyons, raising outdoor pedestrian "
        "temperatures even further while straining power plants during heatwaves. Urban climatologists therefore "
        "advocate passive architectural interventions that prevent excess heat accumulation in the first place.\n"
        "Consider reflective roof coatings and permeable pavements. High-albedo roofing materials bounce a "
        "substantial fraction of incoming sunlight back into the atmosphere, cutting top-floor cooling demand "
        "by nearly a fifth in low-rise commercial buildings. Meanwhile, porous concrete surfaces allow rainwater "
        "to infiltrate underlying gravel beds; subsequent evaporation cools street-level air much like natural "
        "soil does. Equally critical is strategic urban forestry. Rather than planting ornamental saplings "
        "uniformly along wide boulevards, satellite thermal mapping shows that clustering multi-layered canopy "
        "trees near transit stops and west-facing brick walls delivers the steepest drop in pedestrian heat "
        "exposure. Finally, aerodynamic corridor planning preserves prevailing evening breezes from nearby rivers "
        "or hills by staggering building heights along windward edges. When municipalities integrate reflective "
        "materials, targeted shade, and wind corridors into zoning codes rather than treating them as optional "
        "beautification projects, cities achieve durable thermal resilience while simultaneously lowering energy "
        "expenditures for low-income households."
    )

    lecture_2_script = (
        "In this afternoon's seminar on cognitive neuroscience, let us turn to a counterintuitive phenomenon "
        "known as desirable difficulty in human memory consolidation. Students naturally gravitate toward study "
        "routines that feel fluent and reassuring—re-reading highlighted textbook chapters or reviewing summary "
        "slides right before an examination. Because the material looks immediately familiar on the page, learners "
        "experience an illusion of competence, mistaking effortless recognition for durable recall.\n"
        "Controlled memory experiments over the past thirty years tell a strikingly different story. When "
        "learners deliberately introduce structured friction into practice—such as attempting to retrieve concepts "
        "from memory without notes, spacing review sessions across expanding calendar intervals, or interleaving "
        "distinct problem categories within a single study block—short-term performance often looks slower and "
        "more error-prone. Paradoxically, however, those same conditions generate dramatically stronger retention "
        "weeks later and improve the transfer of principles to unfamiliar exam questions.\n"
        "Neuroimaging studies help clarify the underlying mechanism. Effortful retrieval reactivates distributed "
        "cortical networks associated with semantic context, strengthening synaptic pathways far more effectively "
        "than passive exposure. Spacing works in tandem by allowing partial forgetting between sessions; rebuilding "
        "a slightly faded memory trace signals to the brain that the information remains behaviorally relevant. "
        "Interleaving—mixing contrasting grammar structures or mathematical techniques rather than drilling one "
        "type twenty times consecutively—forces learners to practice discrimination, deciding which strategy fits "
        "a given cue before executing the solution.\n"
        "Of course, not every obstacle qualifies as desirable. Cognitive scientists emphasize an important "
        "boundary condition: difficulty helps only when the learner possesses enough foundational knowledge to "
        "succeed with effort and receives timely corrective feedback afterward. Unscaffolded frustration merely "
        "erodes motivation. Designing effective educational tools therefore requires calibrating challenge right "
        "at the edge of current mastery, pairing active retrieval prompts with concise diagnostic explanations."
    )

    lecture_3_script = (
        "Welcome back to our series on industrial ecology and circular supply chains. Today's focus is the "
        "rapidly evolving economics of lithium-ion battery recycling. As electric vehicles and grid-scale storage "
        "installations proliferate globally, millions of battery packs will reach the end of their automotive "
        "service life over the coming decade. Treating retired packs solely as hazardous waste would squander "
        "concentrated reserves of cobalt, nickel, and lithium while intensifying environmental pressure from "
        "primary mineral extraction.\n"
        "Engineers currently evaluate two complementary pathways for retired automotive batteries: second-life "
        "repurposing and direct material recovery. Even after an electric vehicle battery loses twenty percent "
        "of its original driving range, it frequently retains enough electrochemical stability to serve for "
        "another five to eight years in stationary applications, such as buffering solar microgrids or backing up "
        "telecommunications towers. Nonetheless, repurposing faces practical hurdles because packs arrive from "
        "different manufacturers with varied cell chemistries, firmware locks, and degradation histories, making "
        "automated testing costly.\n"
        "When cells degrade beyond stationary thresholds, recycling facilities intervene. Traditional smelting "
        "processes melt shredded batteries at extreme temperatures to reclaim cobalt and nickel, but they consume "
        "substantial energy and lose lithium in slag residue. Newer hydrometallurgical methods dissolve crushed "
        "electrode powder—often called black mass—in chemical solutions at lower temperatures, recovering over "
        "ninety percent of critical metals at battery-grade purity. Even more promising is direct recycling, which "
        "regenerates cathode crystal structures without breaking them down to elemental salts, preserving the "
        "manufacturing value embedded in the original cell.\n"
        "Ultimately, scaling circular battery systems depends on upstream product design as much as chemical "
        "innovation. Standardized digital battery passports that record chemistry and usage history, combined "
        "with modular adhesives that simplify disassembly, will determine whether recycled minerals become "
        "cheaper and cleaner than newly mined ore."
    )

    reading_a_passage = (
        "Across major universities, interdisciplinary research centers are rethinking how scientific findings "
        "travel from laboratory notebooks into public policy. Historically, academic reward systems prioritized "
        "specialized journal publications aimed exclusively at fellow experts, leaving practitioners to "
        "___(26)___ dense technical reports on their own. That communication gap often delayed practical "
        "adoption of promising discoveries, particularly in fast-moving fields such as public health and climate "
        "adaptation. To bridge this divide, several institutions have ___(27)___ dedicated translation teams "
        "composed of data scientists, policy analysts, and science writers who collaborate with investigators "
        "from the earliest stages of a grant. Rather than waiting until a multi-year study concludes, these "
        "specialists hold regular briefings with municipal agencies to clarify which operational questions "
        "require urgent ___(28)___. When researchers understand local budget constraints and regulatory timelines "
        "upfront, they can design field experiments whose outputs remain both scientifically ___(29)___ and "
        "immediately actionable. Critics initially worried that closer engagement with decision-makers might "
        "___(30)___ scholarly independence or steer funding away from fundamental inquiry. In practice, however, "
        "transparent governance charters that separate data validation from political endorsement have largely "
        "___(31)___ those concerns. Equally important, graduate training programs are beginning to ___(32)___ "
        "communication workshops alongside statistical coursework, preparing young scholars to explain uncertainty "
        "without oversimplifying evidence. Early evaluations indicate that projects incorporating structured "
        "stakeholder dialogue achieve noticeably higher policy ___(33)___ while maintaining strong citation "
        "impact in peer-reviewed venues. As complex global challenges increasingly demand coordinated responses, "
        "the ability to connect rigorous inquiry with civic decision-making is no longer a ___(34)___ skill; it "
        "has become an essential pillar of modern university ___(35)___."
    )

    reading_a_bank = {
        "A": "allayed",
        "B": "compromise",
        "C": "decipher",
        "D": "deliberate",
        "E": "established",
        "F": "evidence",
        "G": "integrate",
        "H": "isolated",
        "I": "marginal",
        "J": "mission",
        "K": "rigorous",
        "L": "suspicious",
        "M": "uptake",
        "N": "vacant",
        "O": "withdrawn",
    }

    reading_a_answers = [
        (26, "C", "decipher", "Practitioners had to 'decipher' (interpret) dense technical reports on their own."),
        (27, "E", "established", "Institutions have 'established' dedicated translation teams (present perfect verb)."),
        (28, "F", "evidence", "Operational questions require urgent 'evidence' (noun object of require)."),
        (29, "K", "rigorous", "Paired with 'and immediately actionable', 'scientifically rigorous' is the exact collocation."),
        (30, "B", "compromise", "Modal 'might' takes base verb 'compromise' (undermine scholarly independence)."),
        (31, "A", "allayed", "Transparent charters have largely 'allayed' (relieved/eased) those concerns."),
        (32, "G", "integrate", "Programs are beginning to 'integrate' communication workshops alongside coursework."),
        (33, "M", "uptake", "'Higher policy uptake' refers to greater real-world adoption by policymakers."),
        (34, "I", "marginal", "Contrasted with 'essential pillar', the skill is no longer 'marginal' (minor/peripheral)."),
        (35, "J", "mission", "'Modern university mission' completes the concluding noun phrase cleanly."),
    ]

    reading_b_paragraphs = [
        {
            "label": "A",
            "text": (
                "Walk into almost any metropolitan museum today and you will notice visitors pausing not merely "
                "before oil canvases and marble sculptures, but also before interactive kiosks that reconstruct "
                "ancient workshops in three dimensions. Yet behind these polished displays lies a quieter revolution "
                "taking place in basement conservation laboratories: the systematic digitization of fragile heritage "
                "collections before humidity, light exposure, and physical handling erode them beyond repair."
            ),
        },
        {
            "label": "B",
            "text": (
                "Early digitization drives in the late 1990s were largely pragmatic cataloguing exercises. Curators "
                "photographed artifacts against neutral backdrops using standard commercial cameras, producing modest "
                "reference thumbnails for internal inventory databases. While those initial archives reduced duplicate "
                "acquisitions and simplified loan paperwork between galleries, the resulting images lacked the optical "
                "precision needed to inspect microscopic brushwork or faded ink inscriptions."
            ),
        },
        {
            "label": "C",
            "text": (
                "Over the past decade, multispectral imaging and photogrammetry have transformed digital preservation "
                "from basic documentation into an analytical science. By illuminating manuscripts under narrow bands "
                "of ultraviolet and infrared light, conservators can uncover erased drafts beneath medieval parchment "
                "without applying chemical reagents. Similarly, structured-light scanners capture surface geometry down "
                "to fractions of a millimeter, creating mathematical models accurate enough to guide structural repairs."
            ),
        },
        {
            "label": "D",
            "text": (
                "This leap in fidelity has also altered how geographically dispersed researchers collaborate. Scholars "
                "in regional universities who once waited months for travel stipends to inspect a single fragile "
                "scroll can now examine high-resolution layers remotely, compare pigment signatures across continents, "
                "and annotate shared repositories in real time. Open-access portals launched by national libraries have "
                "reported tenfold surges in scholarly citations once full-resolution files replaced watermarked previews."
            ),
        },
        {
            "label": "E",
            "text": (
                "Nevertheless, converting physical heritage into terabytes of structured data introduces unexpected "
                "vulnerabilities. Magnetic drives degrade within a decade, proprietary file formats fall out of "
                "maintenance, and software ecosystems evolve far faster than stone or parchment. Archivists warn that "
                "without funded migration schedules—periodically verifying checksums and copying assets onto open, "
                "non-proprietary standards—digital replicas can become unreadable sooner than the deteriorating "
                "originals they were meant to safeguard."
            ),
        },
        {
            "label": "F",
            "text": (
                "Financial disparity further complicates the landscape. Flagship institutions in wealthy capitals can "
                "afford climate-controlled imaging studios and full-time metadata engineers, whereas provincial "
                "museums holding irreplaceable local folklore recordings and textiles often struggle to cover routine "
                "roof maintenance. To narrow this divide, several heritage foundations now deploy mobile scanning "
                "vans staffed by rotating technicians who train local curators rather than simply extracting files."
            ),
        },
        {
            "label": "G",
            "text": (
                "Questions of cultural ownership and commercial licensing have proven equally sensitive. When a "
                "publicly funded gallery releases high-resolution scans under unrestricted licenses, educators and "
                "independent designers celebrate the creative freedom, yet smaller museums worry about losing modest "
                "licensing revenue from merchandise and art-book publishers. Indigenous communities have additionally "
                "insisted that sacred ceremonial objects should not be uploaded globally without community consent "
                "governing who may view or reproduce them."
            ),
        },
        {
            "label": "H",
            "text": (
                "Artificial intelligence has recently entered conservation workflows as a force multiplier for "
                "cataloguing backlogs. Machine-learning classifiers can transcribe handwritten nineteenth-century "
                "shipping ledgers, align shattered ceramic fragments virtually before glue touches clay, and flag "
                "subtle flaking patterns across centuries-old murals. Conservators stress, however, that algorithmic "
                "reconstructions remain hypotheses requiring expert verification lest plausible guesses harden into "
                "accepted historical fact."
            ),
        },
        {
            "label": "I",
            "text": (
                "Public engagement studies suggest that digital surrogates rarely cannibalize physical museum "
                "attendance as early skeptics feared. Surveys across twelve European and Asian galleries indicate "
                "that online visitors who explore virtual exhibitions frequently become more motivated to see the "
                "authentic works in person, arriving with deeper contextual questions and spending longer intervals "
                "in adjacent permanent collections."
            ),
        },
        {
            "label": "J",
            "text": (
                "Classroom educators have emerged as some of the most inventive adopters of museum open data. History "
                "and materials-science instructors incorporate downloadable three-dimensional models into laboratory "
                "assignments, allowing undergraduates to measure tool marks on bronze vessels or simulate acoustic "
                "properties of historical instruments that could never be handled physically in a teaching hall."
            ),
        },
        {
            "label": "K",
            "text": (
                "Looking ahead, leading conservation networks agree that technological sophistication must be matched "
                "by institutional humility. Digitization does not replace physical stewardship; rather, it creates a "
                "durable bridge linking fragile material history with wider public curiosity, provided archives invest "
                "as steadily in long-term governance and equitable access as they do in cutting-edge scanners."
            ),
        },
    ]

    reading_b_questions = [
        (36, "E", "Digital files can become inaccessible faster than physical artifacts unless institutions fund periodic format updates.", "Paragraph E warns that without funded migration schedules and open standards, digital replicas can become unreadable sooner than the originals."),
        (37, "C", "Non-invasive optical techniques let specialists read hidden writing under historical manuscripts without chemicals.", "Paragraph C explains how multispectral ultraviolet/infrared imaging uncovers erased drafts beneath medieval parchment without chemical reagents."),
        (38, "I", "Viewing exhibitions online tends to encourage rather than reduce in-person museum visits.", "Paragraph I reports that surveys across twelve galleries show online visitors become more motivated to see authentic works in person."),
        (39, "F", "Traveling equipment teams help underfunded regional museums digitize collections while building local skills.", "Paragraph F describes mobile scanning vans with rotating technicians who train local curators at provincial museums."),
        (40, "B", "First-generation museum digitization primarily served administrative tracking and lacked fine analytical detail.", "Paragraph B notes late-1990s thumbnails helped internal inventory and loans but lacked optical precision for microscopic study."),
        (41, "G", "Releasing unrestricted high-resolution scans creates tension between public reuse, museum revenue, and cultural consent.", "Paragraph G covers educator benefits, smaller museums' licensing income concerns, and indigenous consent for sacred objects."),
        (42, "H", "Automated tools assist in piecing together broken pottery and reading old handwriting, though specialists must validate results.", "Paragraph H details AI transcription and virtual ceramic alignment, emphasizing expert verification."),
        (43, "D", "Removing access barriers and travel needs led to a sharp rise in academic references to archived collections.", "Paragraph D notes remote collaboration and tenfold citation surges after open-access full-resolution portals launched."),
        (44, "J", "University teachers use printable or rotatable artifact models so students can study objects too delicate for classrooms.", "Paragraph J explains how instructors use downloadable 3D models for undergraduate measurement and acoustic simulations."),
        (45, "K", "Long-lasting preservation requires pairing advanced capture hardware with sustained stewardship policies.", "Paragraph K concludes that institutions must invest as steadily in governance and equitable access as in scanners."),
    ]

    reading_c_p1 = (
        "For much of the twentieth century, economists treated urban transit pricing primarily as a straightforward "
        "cost-recovery problem: ticket revenues needed to offset fuel, staffing, and rolling-stock depreciation. "
        "In recent years, however, metropolitan transport authorities have begun viewing fare structures as dynamic "
        "behavioral instruments capable of reshaping citywide congestion and carbon emissions. Several mid-sized "
        "European cities even experimented with zero-fare public transit, hoping that eliminating ticket barriers "
        "would prompt suburban motorists to leave private vehicles at home.\n"
        "Empirical evaluations of these fare-free pilots reveal nuanced outcomes that challenge simplistic policy "
        "assumptions. Ridership undeniably climbed—often by fifteen to thirty percent within the first year—and "
        "low-income households gained meaningful financial relief alongside improved access to evening employment "
        "and clinics. Yet traffic sensors along major arterial highways detected only modest declines in private "
        "automobile volume. Travel-diary interviews explained the discrepancy: most newly generated bus and tram "
        "trips replaced walking or cycling journeys rather than car commutes. For habitual drivers, the decisive "
        "deterrent was rarely the modest price of a bus ticket; it was unreliable arrival intervals, awkward "
        "transfers, and slow travel speeds compared with door-to-door driving.\n"
        "Transport researchers therefore distinguish sharply between equity goals and mode-shift goals. When "
        "municipal budgets are constrained, abolishing fares across the board can inadvertently starve transit "
        "agencies of capital required to buy articulated buses, expand dedicated bus-only lanes, or modernize "
        "signaling systems. In contrast, cities that paired targeted fare subsidies for students, seniors, and "
        "low-wage workers with aggressive investments in service frequency achieved significantly larger reductions "
        "in car dependency. Vienna and Zurich illustrate this balanced strategy: neither offers completely free "
        "rides, yet affordable annual passes combined with punctual three-minute headways and restricted downtown "
        "parking persuade even affluent professionals to commute by rail.\n"
        "Ultimately, fare policy cannot succeed in isolation from street design and land-use planning. Making "
        "public transit financially accessible removes an essential barrier for vulnerable residents, while "
        "convincing motorists to switch demands a network that competes credibly on speed, predictability, and "
        "comfort."
    )

    reading_c_p2 = (
        "In behavioral economics, few findings have captured public imagination as vividly as the concept of "
        "choice overload—the observation that confronting dozens of nearly identical options can paralyze "
        "decision-making and diminish post-purchase satisfaction. A widely cited field experiment conducted in an "
        "upscale grocery store found that shoppers paused frequently at a tasting display featuring twenty-four "
        "varieties of jam, yet they purchased jars at a far higher rate when only six flavors were presented. "
        "Retailers and software designers quickly distilled this study into an intuitive maxim: fewer options "
        "consistently yield happier customers and stronger conversions.\n"
        "Subsequent meta-analyses across dozens of laboratory and commercial settings, however, demonstrate that "
        "the relationship between assortment size and human judgment is considerably more conditional. Researchers "
        "discovered that large catalogs trigger anxiety primarily when consumers lack clear internal preferences, "
        "face tight time constraints, or struggle to compare technical attributes across items. Conversely, "
        "experienced buyers—such as amateur photographers shopping for camera lenses or cyclists comparing frame "
        "geometries—actively welcome expansive selections because wider variety increases the probability of "
        "locating an exact functional match.\n"
        "Digital marketplaces have therefore shifted attention away from arbitrarily shrinking product catalogs "
        "toward redesigning choice architecture. Rather than presenting two hundred unfiltered listings on a "
        "single scroll, effective interfaces organize alternatives into transparent tiers, highlight meaningful "
        "trade-offs, and offer adaptive filtering tools that elicit user priorities step by step. Crucially, "
        "experimental evidence indicates that how options are categorized often matters more than raw option "
        "count. Grouping forty financial plans into four clearly labeled risk profiles produces faster, more "
        "confident selections than displaying fifteen unlabeled plans in alphabetical order.\n"
        "Still, algorithmic curation introduces subtle pitfalls of its own. When recommendation engines optimize "
        "exclusively for immediate click-through rates, they risk narrowing user exposure to familiar defaults "
        "while obscuring niche alternatives that better serve long-term needs. Thoughtful decision environments "
        "strike a delicate equilibrium: reducing cognitive friction without stripping away genuine human agency."
    )

    exam: Dict[str, Any] = {
        "id": eid,
        "title": f"CET-6 Original Mock Exam ({topic})",
        "exam_type": "CET-6",
        "metadata": {
            "generator_mode": "offline",
            "skill_version": skill_version,
            "topic": topic,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_score": 710,
            "duration_minutes": 130,
        },
        "sections": {
            "writing": {
                "directions": (
                    "For this part, you are allowed 30 minutes to write an essay on the role of artificial "
                    "intelligence tools in university learning. You should write at least 150 words but no "
                    "more than 200 words."
                ),
                "prompt": (
                    "Directions: Suppose your university is debating whether to integrate AI tutoring assistants "
                    "into undergraduate courses. Write an essay (at least 150 words, no more than 200 words) "
                    "discussing the benefits and potential risks of AI-assisted learning, and propose practical "
                    "guidelines for students to use such tools responsibly."
                ),
                "reference_essay": (
                    "As artificial intelligence assistants become widely accessible on university campuses, "
                    "educators and students face an urgent question: how should these tools be integrated into "
                    "higher education? When used thoughtfully, AI tutors offer remarkable instructional value. "
                    "They provide instant diagnostic feedback on essays, unpack complex theoretical concepts at "
                    "an individual pace, and help learners identify recurring knowledge gaps that crowded lecture "
                    "halls often overlook.\n\n"
                    "Nevertheless, uncritical reliance on automated answers poses genuine academic risks. "
                    "Outsourcing brainstorming or drafting deprives undergraduates of the productive struggle "
                    "required to build independent reasoning and clear expression. Furthermore, language models "
                    "occasionally fabricate citations or smooth over subtle analytical errors, misleading "
                    "students who skip verification.\n\n"
                    "To capture the advantages while safeguarding intellectual rigor, universities should adopt "
                    "transparent usage guidelines rather than blanket bans. Students ought to treat AI as a "
                    "sparring partner for outlining, counter-argument testing, and post-draft revision—never as "
                    "a substitute for original thinking. By pairing active human inquiry with accountable digital "
                    "assistance, higher education can prepare graduates for an increasingly AI-mediated world."
                ),
            },
            "listening": {
                "long_conversations": [
                    {
                        "id": "LC1",
                        "title": "Conversation One",
                        "script": long_conv_1_script,
                        "questions": [
                            _mcq(1, "Why does Professor Lin view David's fellowship proposal favorably?", {
                                "A": "It targets a concrete operational issue with measurable data.",
                                "B": "It summarizes earlier campus policy debates thoroughly.",
                                "C": "It requires minimal funding from the engineering faculty.",
                                "D": "It compares transit agencies across several major cities.",
                            }, "A", "Professor Lin states that pairing rider wait-time logs with battery efficiency addresses a tangible bottleneck with measurable operational data."),
                            _mcq(2, "What makes David hesitant about his planned four-week observation window?", {
                                "A": "Shuttle drivers may refuse to share route schedules.",
                                "B": "Exam-week ridership shifts could skew his findings.",
                                "C": "Battery sensors take too long to install on buses.",
                                "D": "Winter weather often suspends campus shuttle routes.",
                            }, "B", "David worries that ridership fluctuates sharply during exam weeks, distorting average demand patterns."),
                            _mcq(3, "What does Professor Lin suggest David do to strengthen his baseline data?", {
                                "A": "Extend his live boarding survey through next summer.",
                                "B": "Recruit additional student volunteers for peak hours.",
                                "C": "Combine his survey with archived facilities telemetry.",
                                "D": "Restrict his measurements to weekend shuttle loops.",
                            }, "C", "She advises pairing his live survey with the facilities office's anonymized telemetry from the past two academic years."),
                            _mcq(4, "When would David need to submit an expedited ethics review protocol?", {
                                "A": "If he requests anonymized hourly boarding summaries.",
                                "B": "If he rents portable air-quality monitoring devices.",
                                "C": "If he submits his budget after the November cutoff.",
                                "D": "If he plans to interview bus drivers about fatigue.",
                            }, "D", "Professor Lin explains that interviewing drivers about scheduling fatigue requires submitting an expedited protocol three weeks ahead."),
                        ],
                    },
                    {
                        "id": "LC2",
                        "title": "Conversation Two",
                        "script": long_conv_2_script,
                        "questions": [
                            _mcq(5, "What initially concerns Marcus about the library's second-floor renovation?", {
                                "A": "Quiet study space could become even harder to find.",
                                "B": "Audio recording gear might require paid memberships.",
                                "C": "High school students may crowd the evening workshops.",
                                "D": "Construction noise will close the building all spring.",
                            }, "A", "Marcus says silent study tables are already scarce during finals, so he worries about losing quiet space."),
                            _mcq(6, "What trend motivated the library to convert the periodical area?", {
                                "A": "Local schools requested off-site exam testing halls.",
                                "B": "Print periodical use fell while project-room demand rose.",
                                "C": "Alumni donors asked for a dedicated exhibition gallery.",
                                "D": "Digital magazine subscriptions became far less expensive.",
                            }, "B", "Claire reports that bound print periodical circulation dropped nearly 70% while demand for reservable project rooms tripled."),
                            _mcq(7, "How is the library addressing noise from the new makerspace?", {
                                "A": "By limiting equipment use strictly to weekend mornings.",
                                "B": "By moving fabrication tools to an adjacent annex building.",
                                "C": "By installing acoustic glass walls and keeping floor three quiet.",
                                "D": "By issuing noise-canceling headphones at the front desk.",
                            }, "C", "The renovation uses acoustic glass partitions and keeps the third-floor gallery strictly quiet with 30 extra carrels."),
                            _mcq(8, "How will the equipment upgrades be financed without cutting evening hours?", {
                                "A": "Through higher overdue fines and printer usage fees.",
                                "B": "Through municipal bond funds reserved for public parks.",
                                "C": "Through commercial rentals of the audio booths at night.",
                                "D": "Through a regional grant and alumni workstation donations.",
                            }, "D", "Half is funded by a regional innovation grant and the rest via alumni associations donating refurbished workstations."),
                        ],
                    },
                ],
                "passages": [
                    {
                        "id": "P1",
                        "title": "Passage One",
                        "script": passage_1_script,
                        "questions": [
                            _mcq(9, "What drawback of concrete seawalls do coastal engineers highlight?", {
                                "A": "They worsen nearby beach erosion and need costly upgrades.",
                                "B": "They block commercial shipping lanes during high tides.",
                                "C": "They deteriorate rapidly when exposed to freshwater runoff.",
                                "D": "They require more coastal acreage than natural wetlands.",
                            }, "A", "The passage notes hard seawalls accelerate erosion along adjacent shorelines and require expensive reinforcement as seas rise."),
                            _mcq(10, "What additional benefit do restored salt marshes provide beyond wave reduction?", {
                                "A": "They generate hydroelectric power during tidal shifts.",
                                "B": "They filter farm runoff and support fishery habitats.",
                                "C": "They eliminate the need for harbor levees immediately.",
                                "D": "They lower coastal insurance premiums within one month.",
                            }, "B", "Living shorelines filter agricultural runoff and revitalize nursery habitats for commercial fisheries."),
                            _mcq(11, "What caution do ecological engineers offer regarding biological buffers?", {
                                "A": "They function effectively only in tropical coastal climates.",
                                "B": "They attract invasive species that damage stone breakwaters.",
                                "C": "They take seasons to mature and cannot replace all levees.",
                                "D": "They cost significantly more to maintain than concrete walls.",
                            }, "C", "Ecological engineers caution that biological buffers need several growing seasons and cannot single-handedly replace levees in dense harbors."),
                        ],
                    },
                    {
                        "id": "P2",
                        "title": "Passage Two",
                        "script": passage_2_script,
                        "questions": [
                            _mcq(12, "What did analysts originally expect remote collaboration tools to achieve?", {
                                "A": "Faster onboarding for newly hired software engineers.",
                                "B": "Lower corporate spending on cloud computing infrastructure.",
                                "C": "Greater geographic diversity in regional sales branches.",
                                "D": "More uninterrupted hours for deep work without commutes.",
                            }, "D", "Analysts predicted eliminating daily commutes would automatically expand deep, uninterrupted work hours."),
                            _mcq(13, "What does 'digital presenteeism' describe in the passage?", {
                                "A": "Feeling pressured to appear constantly reachable online.",
                                "B": "Attending physical office meetings while checking email.",
                                "C": "Tracking employee keystrokes with automated software.",
                                "D": "Scheduling cross-timezone calls late in the evening.",
                            }, "A", "Organizational psychologists define digital presenteeism as subtle pressure to show constant availability rather than measurable output."),
                            _mcq(14, "What happened when employees worked mainly in short gaps between meetings?", {
                                "A": "Project timelines accelerated across twelve design teams.",
                                "B": "Error rates and mental fatigue increased noticeably.",
                                "C": "Instant messaging volume declined during morning hours.",
                                "D": "Cross-departmental communication became more transparent.",
                            }, "B", "The longitudinal study found fragmented 20-minute intervals produced more errors and higher cognitive exhaustion."),
                            _mcq(15, "How did successful teams reduce burnout without slowing delivery?", {
                                "A": "By banning chat tools and returning to daily office attendance.",
                                "B": "By cutting weekly project targets by twenty percent.",
                                "C": "By setting shared morning focus windows and urgency norms.",
                                "D": "By hiring dedicated coordinators to answer team messages.",
                            }, "C", "Teams instituted shared communication norms with three-hour morning focus windows and clear distinction between urgent and async updates."),
                        ],
                    },
                ],
                "lectures": [
                    {
                        "id": "L1",
                        "title": "Lecture One",
                        "script": lecture_1_script,
                        "questions": [
                            _mcq(16, "Why are elevated nighttime temperatures in city centers particularly dangerous?", {
                                "A": "They prevent power utilities from repairing damaged lines.",
                                "B": "They accelerate the chemical decay of concrete bridges.",
                                "C": "They trap vehicle exhaust inside underground rail tunnels.",
                                "D": "They hinder cardiovascular recovery from daytime heat stress.",
                            }, "D", "The speaker explains that human cardiovascular systems rely on cooler evening air to recover from daytime thermal stress."),
                            _mcq(17, "What unintended problem arises from relying heavily on air conditioning?", {
                                "A": "Exhaust heat warms streets further while straining grids.",
                                "B": "Indoor humidity drops too low for residential comfort.",
                                "C": "Older apartments lack wiring for central cooling ducts.",
                                "D": "Refrigerant leaks contaminate municipal stormwater beds.",
                            }, "A", "Condenser units exhaust waste heat into narrow street canyons, raising outdoor pedestrian temperatures and straining power plants."),
                            _mcq(18, "What does satellite thermal mapping recommend for urban tree planting?", {
                                "A": "Spacing uniform ornamental trees along wide boulevards.",
                                "B": "Clustering canopy trees by transit stops and west walls.",
                                "C": "Replacing all roadside shrubs with drought-tolerant grass.",
                                "D": "Concentrating municipal parks strictly on suburban edges.",
                            }, "B", "Thermal mapping shows clustering multi-layered canopy trees near transit stops and west-facing walls gives the steepest cooling drop."),
                        ],
                    },
                    {
                        "id": "L2",
                        "title": "Lecture Two",
                        "script": lecture_2_script,
                        "questions": [
                            _mcq(19, "Why does re-reading highlighted notes often mislead students?", {
                                "A": "It consumes too much time relative to practice exams.",
                                "B": "It focuses attention only on introductory definitions.",
                                "C": "Familiarity creates a false sense of lasting mastery.",
                                "D": "Visual highlights interfere with auditory memory cues.",
                            }, "C", "Because re-read material looks familiar, learners experience an illusion of competence, mistaking recognition for recall."),
                            _mcq(20, "How does interleaving distinct problem types help learners?", {
                                "A": "It eliminates errors during the very first practice block.",
                                "B": "It shortens the total study hours needed before finals.",
                                "C": "It keeps motivation high through predictable repetition.",
                                "D": "It trains students to identify which method fits a cue.",
                            }, "D", "Interleaving forces learners to practice discrimination—deciding which strategy fits a given cue before solving."),
                            _mcq(21, "What condition is required for difficulty to be genuinely desirable?", {
                                "A": "Sufficient prior foundation plus timely corrective feedback.",
                                "B": "Strict time limits without access to reference glossaries.",
                                "C": "Group competition that ranks weekly quiz performance.",
                                "D": "Daily memorization drills covering unrelated subjects.",
                            }, "A", "Cognitive scientists note difficulty helps only when learners have foundational knowledge to succeed with effort and receive timely feedback."),
                        ],
                    },
                    {
                        "id": "L3",
                        "title": "Lecture Three",
                        "script": lecture_3_script,
                        "questions": [
                            _mcq(22, "Why can retired electric vehicle batteries still serve in stationary storage?", {
                                "A": "Stationary grids operate only during low-demand winters.",
                                "B": "They keep enough stability despite twenty percent range loss.",
                                "C": "Utility firms automatically replace their damaged casings.",
                                "D": "Solar microgrids require much higher voltage than vehicles.",
                            }, "B", "Even after losing 20% driving range, EV packs retain enough electrochemical stability for 5–8 years of stationary use."),
                            _mcq(23, "What makes repurposing retired battery packs operationally expensive today?", {
                                "A": "Shipping regulations prohibit transporting used lithium cells.",
                                "B": "Stationary grid operators prefer lead-acid backup banks.",
                                "C": "Varied chemistries and firmware locks complicate testing.",
                                "D": "Cobalt prices fluctuate too sharply to sign long contracts.",
                            }, "C", "Packs arrive from different makers with varied chemistries, firmware locks, and degradation histories, making automated testing costly."),
                            _mcq(24, "What advantage does direct recycling offer over traditional smelting?", {
                                "A": "It operates without any water or electricity inputs.",
                                "B": "It works identically on every household alkaline battery.",
                                "C": "It melts shredded packs faster at higher furnace heat.",
                                "D": "It preserves cathode structures and embedded cell value.",
                            }, "D", "Direct recycling regenerates cathode crystal structures without breaking them down to elemental salts, preserving manufacturing value."),
                            _mcq(25, "What upstream change does the speaker say will help scale circular batteries?", {
                                "A": "Digital battery passports and easier-to-disassemble designs.",
                                "B": "Higher import tariffs on newly mined nickel and cobalt.",
                                "C": "Mandatory five-year replacement cycles for passenger cars.",
                                "D": "Subsidies encouraging consumers to store spare packs at home.",
                            }, "A", "Standardized digital battery passports and modular adhesives simplifying disassembly will make recycled minerals competitive."),
                        ],
                    },
                ],
            },
            "reading_a_banked_cloze": {
                "directions": (
                    "In this section, there is a passage with ten blanks. You are required to select one word "
                    "for each blank from a list of choices given in a word bank following the passage. You may "
                    "not use any of the words in the bank more than once."
                ),
                "passage": reading_a_passage,
                "word_bank": reading_a_bank,
                "questions": [
                    {"number": n, "answer": ans, "word": word, "explanation": exp}
                    for n, ans, word, exp in reading_a_answers
                ],
            },
            "reading_b_matching": {
                "title": "Preserving Material History in the Digital Era",
                "directions": (
                    "In this section, you are going to read a passage with ten statements attached to it. Each "
                    "statement contains information given in one of the paragraphs. Identify the paragraph from "
                    "which the information is derived."
                ),
                "paragraphs": reading_b_paragraphs,
                "questions": [
                    {"number": n, "statement": stmt, "answer": ans, "explanation": exp}
                    for n, ans, stmt, exp in reading_b_questions
                ],
            },
            "reading_c_careful": {
                "passages": [
                    {
                        "id": "RC1",
                        "title": "Rethinking Fare-Free Urban Transit",
                        "text": reading_c_p1,
                        "questions": [
                            _mcq(46, "How have metropolitan transport authorities recently reframed fare policy?", {
                                "A": "As a straightforward accounting tool to offset fuel bills.",
                                "B": "As a behavioral lever to influence congestion and emissions.",
                                "C": "As a temporary stimulus for downtown retail districts.",
                                "D": "As a legal requirement for receiving national rail grants.",
                            }, "B", "Paragraph 1 explains that authorities now view fare structures as dynamic behavioral instruments capable of reshaping congestion and emissions."),
                            _mcq(47, "What did empirical studies of fare-free European transit pilots reveal?", {
                                "A": "Highway car traffic dropped sharply within twelve months.",
                                "B": "Ticket revenue losses were offset by higher parking fees.",
                                "C": "Ridership rose mainly by drawing walkers and cyclists.",
                                "D": "Suburban commuters switched immediately to light rail.",
                            }, "C", "Paragraph 2 shows ridership rose 15–30%, but most new trips replaced walking or cycling rather than car commutes."),
                            _mcq(48, "According to travel-diary interviews, what mainly keeps motorists from riding transit?", {
                                "A": "High single-ride ticket prices during peak rush hours.",
                                "B": "Limited seating capacity on newly purchased tram cars.",
                                "C": "Unfamiliarity with mobile payment apps at bus stops.",
                                "D": "Unreliable intervals, awkward transfers, and slower trips.",
                            }, "D", "Paragraph 2 notes the decisive deterrent for drivers was unreliable arrival intervals, awkward transfers, and slow travel speeds."),
                            _mcq(49, "Why does the author cite Vienna and Zurich in Paragraph 3?", {
                                "A": "To show affordable passes plus high frequency reduce driving.",
                                "B": "To argue that universal free transit works best in capitals.",
                                "C": "To illustrate how downtown parking expansions aid suburbs.",
                                "D": "To demonstrate that rail networks need no public subsidies.",
                            }, "A", "Paragraph 3 cites Vienna and Zurich as balanced examples where affordable annual passes and punctual 3-minute headways persuade even affluent commuters to take rail."),
                            _mcq(50, "What is the author's main conclusion about urban transit reform?", {
                                "A": "Abolishing fares is the quickest path to zero emissions.",
                                "B": "Targeted affordability must pair with reliable, fast service.",
                                "C": "Municipalities should privatize bus routes to fund rail.",
                                "D": "Walking and cycling infrastructure matters more than transit.",
                            }, "B", "Paragraph 4 concludes that financial accessibility helps vulnerable riders, while winning over motorists requires speed, predictability, and comfort."),
                        ],
                    },
                    {
                        "id": "RC2",
                        "title": "Beyond Choice Overload in Digital Marketplaces",
                        "text": reading_c_p2,
                        "questions": [
                            _mcq(51, "What conclusion did retailers quickly draw from the famous jam-tasting study?", {
                                "A": "Upscale shoppers prefer sampling unfamiliar fruit flavors.",
                                "B": "Larger store displays always increase overall foot traffic.",
                                "C": "Offering fewer options reliably boosts sales and satisfaction.",
                                "D": "Packaging color influences buyers more than product variety.",
                            }, "C", "Paragraph 1 states retailers distilled the study into the maxim that fewer options consistently yield happier customers and stronger conversions."),
                            _mcq(52, "When are consumers most likely to experience choice overload, per later meta-analyses?", {
                                "A": "When comparing familiar brands they buy every month.",
                                "B": "When browsing niche equipment tied to a longtime hobby.",
                                "C": "When shopping online without any promotional discounts.",
                                "D": "When lacking clear preferences or facing time pressure.",
                            }, "D", "Paragraph 2 explains large catalogs trigger anxiety mainly when buyers lack clear internal preferences, face tight time limits, or struggle to compare attributes."),
                            _mcq(53, "Why do experienced buyers often appreciate expansive product selections?", {
                                "A": "Wider variety raises the odds of finding an exact match.",
                                "B": "Technical listings are usually priced lower in bulk.",
                                "C": "They enjoy spending extra hours reading user reviews.",
                                "D": "Small catalogs rarely include manufacturer warranties.",
                            }, "A", "Paragraph 2 notes experienced buyers welcome expansive selections because wider variety increases the probability of locating an exact functional match."),
                            _mcq(54, "What does experimental evidence suggest about organizing complex product catalogs?", {
                                "A": "Alphabetical lists help users verify every technical detail.",
                                "B": "Clear categorization can matter more than raw item count.",
                                "C": "Hiding price differences speeds up financial plan selection.",
                                "D": "Limiting screens to six items eliminates buyer regret.",
                            }, "B", "Paragraph 3 highlights that grouping 40 plans into 4 clear risk profiles yields faster, more confident choices than 15 unlabeled alphabetical plans."),
                            _mcq(55, "What risk does the author associate with click-optimized recommendation engines?", {
                                "A": "They overwhelm users with unrelated technical specifications.",
                                "B": "They slow page loading times on mobile shopping apps.",
                                "C": "They narrow exposure to defaults and hide niche fits.",
                                "D": "They require manual preference surveys before checkout.",
                            }, "C", "Paragraph 4 warns that engines optimizing solely for immediate clicks risk narrowing exposure to familiar defaults and obscuring niche alternatives."),
                        ],
                    },
                ],
            },
            "translation": {
                "directions": (
                    "For this part, you are allowed 30 minutes to translate a passage from Chinese into English."
                ),
                "source_chinese": (
                    "近年来，中国各大高校与科研院所不断加强绿色低碳校园建设，将可持续发展理念融入日常教学与校园生活。"
                    "许多学校通过升级老旧建筑的节能照明与智能温控系统，显著降低了冬季供暖和夏季制冷的能源消耗。"
                    "与此同时，校园内广泛推广共享单车、电动微循环巴士以及无纸化教务服务，引导师生养成低碳出行和节约资源的习惯。"
                    "不少高校还开设了生态文明与气候治理相关课程，鼓励大学生围绕垃圾分类、雨水回收和社区节能开展社会实践。"
                    "这些举措不仅改善了校园环境，也培养了青年一代承担社会责任、推动绿色发展的行动力。"
                ),
                "reference_english": (
                    "In recent years, universities and research institutes across China have continuously strengthened "
                    "the construction of green, low-carbon campuses, integrating the concept of sustainable development "
                    "into daily teaching and campus life. By upgrading energy-saving lighting and smart temperature "
                    "control systems in older buildings, many institutions have significantly reduced energy consumption "
                    "for winter heating and summer cooling. Meanwhile, shared bicycles, electric campus shuttle buses, "
                    "and paperless academic administration services have been widely promoted to encourage faculty and "
                    "students to adopt low-carbon commuting and resource-saving habits. Many universities have also "
                    "introduced courses on ecological civilization and climate governance, inspiring students to conduct "
                    "social practice projects centered on waste sorting, rainwater harvesting, and community energy "
                    "conservation. These initiatives have not only improved campus environments, but also cultivated the "
                    "younger generation's capacity to shoulder social responsibility and advance green development."
                ),
            },
        },
    }
    return exam


def generate_exam(
    mode: str = "auto",
    skill_path: Optional[Path] = None,
    topic: str = "Digital Transformation & Sustainable Urban Living",
    exam_id: Optional[str] = None,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate a CET-6 mock exam using LLM or deterministic offline mode."""
    chosen = mode
    if chosen == "auto":
        chosen = "llm" if is_llm_configured() else "offline"

    skill_text = ""
    if skill_path and skill_path.exists():
        skill_text = skill_path.read_text(encoding="utf-8")

    if chosen == "llm":
        return generate_exam_llm(
            skill_text=skill_text,
            topic=topic,
            exam_id=exam_id,
            model=model,
        )
    if chosen == "offline":
        return generate_exam_offline(topic=topic, exam_id=exam_id)
    raise ValueError(f"Unsupported generation mode: {mode!r}. Use 'auto', 'llm', or 'offline'.")
