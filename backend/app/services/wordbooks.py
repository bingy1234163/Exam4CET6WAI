"""
Curated & Classic Open Vocabulary Wordbooks + Universal Importer
(Anki .apkg, Anki/Quizlet .txt/.tsv, CSV, JSON, UTF-8 & GBK/ANSI).
"""

from __future__ import annotations

import csv
import html
import io
import json
import os
import re
import sqlite3
import tempfile
import zipfile
from typing import Any, Dict, List, Tuple

from .flashcard_engine import CET6_CORE_WORDBOOK, DECK_META, create_flashcard

# Extra rich CET-6 Core high-frequency words extending CET6_CORE_WORDBOOK
CET6_CORE_EXTRA: List[Dict[str, str]] = [
    {"word": "advocate", "phonetic": "/ˈædvəkeɪt/", "pos": "v./n.", "meaning": "提倡；拥护；倡导者", "meaning_en": "publicly recommend or support", "source_sentence": "Many educators advocate integrating critical thinking into first-year university courses.", "collocations": "advocate for; staunch advocate"},
    {"word": "allocate", "phonetic": "/ˈæləkeɪt/", "pos": "v.", "meaning": "分配；拨出（资金/时间）", "meaning_en": "distribute resources or duties for a particular purpose", "source_sentence": "Universities should allocate more funding to undergraduate research labs.", "collocations": "allocate resources; allocate budget"},
    {"word": "arbitrary", "phonetic": "/ˈɑːrbɪtreri/", "pos": "adj.", "meaning": "任意的；武断的", "meaning_en": "based on random choice rather than reason or system", "source_sentence": "Grading rubrics prevent arbitrary scoring in large-scale English exams.", "collocations": "arbitrary decision; arbitrary rule"},
    {"word": "coherent", "phonetic": "/koʊˈhɪrənt/", "pos": "adj.", "meaning": "连贯的；条理清晰的", "meaning_en": "logical and consistent", "source_sentence": "A band-14 CET-6 essay requires a coherent thesis supported by clear examples.", "collocations": "coherent argument; coherent strategy"},
    {"word": "compelling", "phonetic": "/kəmˈpelɪŋ/", "pos": "adj.", "meaning": "令人信服的；引人注目的", "meaning_en": "evoking interest or conviction powerfully", "source_sentence": "The report offered compelling evidence that sleep boosts long-term retention.", "collocations": "compelling evidence; compelling reason"},
    {"word": "conducive", "phonetic": "/kənˈduːsɪv/", "pos": "adj.", "meaning": "有助于……的；有益的", "meaning_en": "making a certain situation or outcome likely or possible", "source_sentence": "A quiet library environment is conducive to deep reading comprehension.", "collocations": "be conducive to learning"},
    {"word": "consensus", "phonetic": "/kənˈsensəs/", "pos": "n.", "meaning": "共识；一致意见", "meaning_en": "a general agreement among a group", "source_sentence": "Scientists reached a broad consensus on accelerating renewable grid storage.", "collocations": "reach a consensus; growing consensus"},
    {"word": "constrain", "phonetic": "/kənˈstreɪn/", "pos": "v.", "meaning": "限制；约束", "meaning_en": "severely restrict the scope or activity of", "source_sentence": "Tight deadlines often constrain how thoroughly teams can validate prototypes.", "collocations": "constrain growth; financial constraints"},
    {"word": "controversial", "phonetic": "/ˌkɒntrəˈvɜːrʃl/", "pos": "adj.", "meaning": "有争议的", "meaning_en": "giving rise to public disagreement", "source_sentence": "Facial recognition in classrooms remains a controversial privacy issue.", "collocations": "controversial policy; spark controversy"},
    {"word": "correlate", "phonetic": "/ˈkɒrəleɪt/", "pos": "v.", "meaning": "相关；相互关联", "meaning_en": "have a mutual relationship or connection", "source_sentence": "Daily active recall strongly correlates with higher CET-6 reading scores.", "collocations": "correlate closely with; positive correlation"},
    {"word": "credible", "phonetic": "/ˈkredəbl/", "pos": "adj.", "meaning": "可信的；可靠的", "meaning_en": "able to be believed; convincing", "source_sentence": "Journalists must verify claims through at least two credible sources.", "collocations": "credible source; credible threat"},
    {"word": "crucial", "phonetic": "/ˈkruːʃl/", "pos": "adj.", "meaning": "至关重要的；决定性的", "meaning_en": "of great importance; decisive", "source_sentence": "Time management is crucial during the 40-minute CET-6 Reading section.", "collocations": "play a crucial role; crucial factor"},
    {"word": "curb", "phonetic": "/kɜːrb/", "pos": "v./n.", "meaning": "抑制；控制；路缘", "meaning_en": "restrain or keep in check", "source_sentence": "Municipal governments introduced congestion pricing to curb peak-hour emissions.", "collocations": "curb inflation; curb carbon emissions"},
    {"word": "deficiency", "phonetic": "/dɪˈfɪʃnsi/", "pos": "n.", "meaning": "缺乏；不足；缺陷", "meaning_en": "a lack or shortage", "source_sentence": "Diagnostic mock tests quickly expose any deficiency in listening inference.", "collocations": "vitamin deficiency; address a deficiency"},
    {"word": "depict", "phonetic": "/dɪˈpɪkt/", "pos": "v.", "meaning": "描绘；刻画", "meaning_en": "represent by drawing, painting, or words", "source_sentence": "The documentary vividly depicts the daily life of marine biologists.", "collocations": "depict accurately; vividly depict"},
    {"word": "diminish", "phonetic": "/dɪˈmɪnɪʃ/", "pos": "v.", "meaning": "减少；削弱；降低", "meaning_en": "make or become less", "source_sentence": "Constant notifications diminish sustained attention during exam preparation.", "collocations": "diminish over time; diminishing returns"},
    {"word": "disrupt", "phonetic": "/dɪsˈrʌpt/", "pos": "v.", "meaning": "扰乱；颠覆", "meaning_en": "interrupt an event, activity, or process", "source_sentence": "Autonomous logistics could disrupt traditional last-mile delivery networks.", "collocations": "disrupt the market; disruptive innovation"},
    {"word": "diverse", "phonetic": "/daɪˈvɜːrs/", "pos": "adj.", "meaning": "多样的；多元化的", "meaning_en": "showing a great deal of variety", "source_sentence": "Reading diverse nonfiction genres builds broad background knowledge for CET-6.", "collocations": "culturally diverse; diverse perspectives"},
    {"word": "elaborate", "phonetic": "/ɪˈlæbəreɪt/", "pos": "v./adj.", "meaning": "详述；精心制作的", "meaning_en": "develop or present in detail", "source_sentence": "Could you elaborate on how spaced repetition prevents forgetting?", "collocations": "elaborate on; elaborate plan"},
    {"word": "eligible", "phonetic": "/ˈelɪdʒəbl/", "pos": "adj.", "meaning": "有资格的；符合条件的", "meaning_en": "having the right to do or obtain something", "source_sentence": "Students who pass CET-4 are eligible to register for the CET-6 exam.", "collocations": "be eligible for; eligible candidate"},
    {"word": "empirical", "phonetic": "/ɪmˈpɪrɪkl/", "pos": "adj.", "meaning": "实证的；以实验为依据的", "meaning_en": "based on observation or experience rather than pure theory", "source_sentence": "The conclusion rests on empirical data collected from 12,000 learners.", "collocations": "empirical evidence; empirical study"},
    {"word": "endorse", "phonetic": "/ɪnˈdɔːrs/", "pos": "v.", "meaning": "赞同；支持；代言", "meaning_en": "declare public approval or support of", "source_sentence": "The committee unanimously endorsed the new campus sustainability plan.", "collocations": "endorse a proposal; widely endorsed"},
    {"word": "enhance", "phonetic": "/ɪnˈhæns/", "pos": "v.", "meaning": "提高；增强；改善", "meaning_en": "intensify, increase, or further improve quality", "source_sentence": "Shadowing native audio clips can rapidly enhance listening speed.", "collocations": "enhance efficiency; enhance user experience"},
    {"word": "envisage", "phonetic": "/ɪnˈvɪzɪdʒ/", "pos": "v.", "meaning": "设想；展望", "meaning_en": "contemplate or conceive of as a future possibility", "source_sentence": "Urban planners envisage zero-emission corridors linking every university town.", "collocations": "envisage a future; difficult to envisage"},
    {"word": "fluctuate", "phonetic": "/ˈflʌktʃueɪt/", "pos": "v.", "meaning": "波动；起伏不定", "meaning_en": "rise and fall irregularly in number or amount", "source_sentence": "Mock exam scores may fluctuate before stabilizing above your target band.", "collocations": "fluctuate wildly; price fluctuations"},
    {"word": "foster", "phonetic": "/ˈfɒstər/", "pos": "v.", "meaning": "培养；促进；助长", "meaning_en": "encourage the development of something desirable", "source_sentence": "Study squads foster accountability and keep daily streaks alive.", "collocations": "foster innovation; foster collaboration"},
    {"word": "hamper", "phonetic": "/ˈhæmpər/", "pos": "v.", "meaning": "妨碍；阻碍", "meaning_en": "hinder or impede the movement or progress of", "source_sentence": "Weak vocabulary can hamper reading speed on long academic passages.", "collocations": "hamper progress; severely hampered"},
    {"word": "imminent", "phonetic": "/ˈɪmɪnənt/", "pos": "adj.", "meaning": "即将发生的；迫在眉睫的", "meaning_en": "about to happen", "source_sentence": "With the June CET-6 exam imminent, focus on high-ROI error replay.", "collocations": "imminent deadline; imminent danger"},
    {"word": "incentive", "phonetic": "/ɪnˈsentɪv/", "pos": "n.", "meaning": "激励；动机；刺激", "meaning_en": "a thing that motivates or encourages someone", "source_sentence": "Action points and squad badges provide a playful incentive to practice daily.", "collocations": "financial incentive; strong incentive"},
    {"word": "inherent", "phonetic": "/ɪnˈhɪrənt/", "pos": "adj.", "meaning": "固有的；内在的", "meaning_en": "existing in something as a permanent, essential attribute", "source_sentence": "Every statistical model carries inherent uncertainty that researchers must report.", "collocations": "inherent risk; inherent advantage"},
    {"word": "jeopardize", "phonetic": "/ˈdʒepərdaɪz/", "pos": "v.", "meaning": "危及；损害", "meaning_en": "put someone or something into a situation of danger or loss", "source_sentence": "Spending too long on Passage 1 can jeopardize your Reading C score.", "collocations": "jeopardize safety; jeopardize a deal"},
    {"word": "lucrative", "phonetic": "/ˈluːkrətɪv/", "pos": "adj.", "meaning": "利润丰厚的；赚钱的", "meaning_en": "producing a great deal of profit", "source_sentence": "Renewable battery recycling has evolved into a lucrative green industry.", "collocations": "lucrative market; lucrative career"},
]

OXFORD_B2_C1_WORDS: List[Dict[str, str]] = [
    {"word": "acknowledge", "phonetic": "/əkˈnɒlɪdʒ/", "pos": "v.", "meaning": "承认；致谢；认可", "meaning_en": "accept or admit the existence or truth of", "source_sentence": "A balanced essay should acknowledge counterarguments before refuting them.", "collocations": "acknowledge a mistake; widely acknowledged"},
    {"word": "acquaintance", "phonetic": "/əˈkweɪntəns/", "pos": "n.", "meaning": "熟人；了解", "meaning_en": "a person one knows slightly, not a close friend", "source_sentence": "She met her future startup co-founder through a campus acquaintance.", "collocations": "make someone's acquaintance; casual acquaintance"},
    {"word": "aesthetic", "phonetic": "/esˈθetɪk/", "pos": "adj./n.", "meaning": "审美的；美学的", "meaning_en": "concerned with beauty or the appreciation of beauty", "source_sentence": "Minimalist library architecture blends aesthetic appeal with practical acoustics.", "collocations": "aesthetic value; aesthetic sense"},
    {"word": "affluent", "phonetic": "/ˈæfluənt/", "pos": "adj.", "meaning": "富裕的；富足的", "meaning_en": "having a great deal of money; wealthy", "source_sentence": "Consumer habits in affluent coastal cities are shifting toward experiential travel.", "collocations": "affluent society; affluent neighborhood"},
    {"word": "ambiguous", "phonetic": "/æmˈbɪɡjuəs/", "pos": "adj.", "meaning": "模棱两可的；含糊不清的", "meaning_en": "open to more than one interpretation", "source_sentence": "Avoid ambiguous pronouns in CET-6 translation sentences.", "collocations": "ambiguous wording; remain ambiguous"},
    {"word": "apparatus", "phonetic": "/ˌæpəˈrætəs/", "pos": "n.", "meaning": "仪器；设备；机构", "meaning_en": "technical equipment or machinery needed for a purpose", "source_sentence": "Students calibrated the optical apparatus before starting the physics lab.", "collocations": "laboratory apparatus; breathing apparatus"},
    {"word": "articulate", "phonetic": "/ɑːrˈtɪkjuleɪt/", "pos": "v./adj.", "meaning": "清晰表达；口齿伶俐的", "meaning_en": "express an idea or feeling fluently and coherently", "source_sentence": "Practicing aloud helps learners articulate complex viewpoints with confidence.", "collocations": "articulate clearly; articulate speaker"},
    {"word": "benchmark", "phonetic": "/ˈbentʃmɑːrk/", "pos": "n./v.", "meaning": "基准；标杆", "meaning_en": "a standard or point of reference against which things may be compared", "source_sentence": "Your first full mock test serves as an honest score benchmark.", "collocations": "set a benchmark; industry benchmark"},
    {"word": "bolster", "phonetic": "/ˈboʊlstər/", "pos": "v.", "meaning": "支持；加强；巩固", "meaning_en": "support or strengthen", "source_sentence": "Concrete statistics bolster the persuasiveness of your argument.", "collocations": "bolster confidence; bolster the economy"},
    {"word": "candid", "phonetic": "/ˈkændɪd/", "pos": "adj.", "meaning": "坦率的；直言不讳的", "meaning_en": "truthful and straightforward; frank", "source_sentence": "The mentor offered candid feedback on the draft's weak topic sentences.", "collocations": "candid opinion; candid discussion"},
    {"word": "chronic", "phonetic": "/ˈkrɒnɪk/", "pos": "adj.", "meaning": "慢性的；长期的", "meaning_en": "persisting for a long time or constantly recurring", "source_sentence": "Chronic procrastination turns manageable coursework into last-minute panic.", "collocations": "chronic stress; chronic shortage"},
    {"word": "cognitive", "phonetic": "/ˈkɒɡnətɪv/", "pos": "adj.", "meaning": "认知的；思维的", "meaning_en": "relating to mental processes of perception, memory, and reasoning", "source_sentence": "Active retrieval strengthens cognitive pathways far more than passive rereading.", "collocations": "cognitive load; cognitive flexibility"},
    {"word": "conscientious", "phonetic": "/ˌkɒnʃiˈenʃəs/", "pos": "adj.", "meaning": "认真负责的；一丝不苟的", "meaning_en": "wishing to do one's work or duty well and thoroughly", "source_sentence": "Conscientious note-taking turns every wrong answer into future exam points.", "collocations": "conscientious student; conscientious effort"},
    {"word": "contemplate", "phonetic": "/ˈkɒntəmpleɪt/", "pos": "v.", "meaning": "沉思；打算；考虑", "meaning_en": "look thoughtfully for a long time; think deeply about", "source_sentence": "Many seniors contemplate graduate school versus immediate industry roles.", "collocations": "contemplate a move; deeply contemplate"},
    {"word": "culminate", "phonetic": "/ˈkʌlmɪneɪt/", "pos": "v.", "meaning": "达到顶点；以……告终", "meaning_en": "reach a climax or point of highest development", "source_sentence": "Months of disciplined PDCA cycles culminate on CET-6 exam morning.", "collocations": "culminate in success"},
    {"word": "deplete", "phonetic": "/dɪˈpliːt/", "pos": "v.", "meaning": "耗尽；使枯竭", "meaning_en": "use up the supply or resources of", "source_sentence": "Over-extraction can rapidly deplete underground freshwater aquifers.", "collocations": "deplete resources; ozone depletion"},
    {"word": "diligent", "phonetic": "/ˈdɪlɪdʒənt/", "pos": "adj.", "meaning": "勤奋的；孜孜不倦的", "meaning_en": "having or showing care and conscientiousness in one's work", "source_sentence": "Diligent daily 15-minute flashcard sessions outperform weekend cramming.", "collocations": "diligent learner; diligent research"},
    {"word": "eloquent", "phonetic": "/ˈeləkwənt/", "pos": "adj.", "meaning": "雄辩的；有说服力的", "meaning_en": "fluent or persuasive in speaking or writing", "source_sentence": "Her eloquent keynote inspired hundreds of engineering undergraduates.", "collocations": "eloquent speech; eloquent testimony"},
    {"word": "empathy", "phonetic": "/ˈempəθi/", "pos": "n.", "meaning": "同理心；共情", "meaning_en": "the ability to understand and share the feelings of another", "source_sentence": "Human-centered product design begins with genuine empathy for users.", "collocations": "show empathy; build empathy"},
    {"word": "erratic", "phonetic": "/ɪˈrætɪk/", "pos": "adj.", "meaning": "不稳定的；反复无常的", "meaning_en": "not even or regular in pattern or movement; unpredictable", "source_sentence": "Erratic sleep schedules undermine memory consolidation during exam week.", "collocations": "erratic behavior; erratic weather"},
    {"word": "feasible", "phonetic": "/ˈfiːzəbl/", "pos": "adj.", "meaning": "可行的；行得通的", "meaning_en": "possible to do easily or conveniently", "source_sentence": "A 30-day score-ROI plan makes a 60-point jump realistically feasible.", "collocations": "economically feasible; feasible solution"},
    {"word": "formidable", "phonetic": "/ˈfɔːrmɪdəbl/", "pos": "adj.", "meaning": "令人敬畏的；强大的；艰巨的", "meaning_en": "inspiring fear or respect through being impressively large or capable", "source_sentence": "Long academic reading passages look formidable until you master paragraph mapping.", "collocations": "formidable challenge; formidable opponent"},
    {"word": "grapple", "phonetic": "/ˈɡræpl/", "pos": "v.", "meaning": "努力解决；搏斗", "meaning_en": "struggle with or work hard to deal with a difficult problem", "source_sentence": "Universities worldwide grapple with setting fair AI-assisted homework policies.", "collocations": "grapple with a dilemma"},
    {"word": "indispensable", "phonetic": "/ˌɪndɪˈspensəbl/", "pos": "adj.", "meaning": "不可或缺的；必不可少的", "meaning_en": "absolutely necessary", "source_sentence": "Evidence-based error replay is an indispensable habit for breaking 550+.", "collocations": "indispensable tool; become indispensable"},
    {"word": "intricate", "phonetic": "/ˈɪntrɪkət/", "pos": "adj.", "meaning": "错综复杂的；精细的", "meaning_en": "very complicated or detailed", "source_sentence": "Traditional Suzhou embroidery is prized for its intricate silk patterns.", "collocations": "intricate design; intricate network"},
    {"word": "meticulous", "phonetic": "/məˈtɪkjələs/", "pos": "adj.", "meaning": "一丝不苟的；极其细致的", "meaning_en": "showing great attention to detail; very careful and precise", "source_sentence": "Meticulous proofreading catches verb-tense slips in the final two minutes.", "collocations": "meticulous attention to detail"},
    {"word": "nuance", "phonetic": "/ˈnjuːɑːns/", "pos": "n.", "meaning": "细微差别", "meaning_en": "a subtle difference in meaning, expression, or sound", "source_sentence": "CET-6 Reading C questions frequently test subtle nuances in the author's tone.", "collocations": "subtle nuance; capture every nuance"},
    {"word": "obsolete", "phonetic": "/ˌɒbsəˈliːt/", "pos": "adj.", "meaning": "过时的；淘汰的", "meaning_en": "no longer produced or used; out of date", "source_sentence": "Rapid software updates can make static printed manuals obsolete within months.", "collocations": "render obsolete; become obsolete"},
    {"word": "pervasive", "phonetic": "/pərˈveɪsɪv/", "pos": "adj.", "meaning": "普遍的；无处不在的；渗透性的", "meaning_en": "spreading widely throughout an area or group", "source_sentence": "Algorithmic recommendations have a pervasive influence on student reading habits.", "collocations": "pervasive impact; pervasive trend"},
    {"word": "reconcile", "phonetic": "/ˈrekənsaɪl/", "pos": "v.", "meaning": "调和；使一致；和解", "meaning_en": "make two incompatible ideas or accounts coexist harmoniously", "source_sentence": "Policy makers try to reconcile rapid AI deployment with workforce stability.", "collocations": "reconcile differences; hard to reconcile"},
]

TOEFL_IELTS_WORDS: List[Dict[str, str]] = [
    {"word": "aberration", "phonetic": "/ˌæbəˈreɪʃn/", "pos": "n.", "meaning": "反常现象；偏差", "meaning_en": "a departure from what is normal, usual, or expected", "source_sentence": "Climatologists warned that the record heatwave was not a one-off aberration.", "collocations": "statistical aberration; temporary aberration"},
    {"word": "altruistic", "phonetic": "/ˌæltruˈɪstɪk/", "pos": "adj.", "meaning": "利他的；无私的", "meaning_en": "showing a disinterested and selfless concern for others", "source_sentence": "Open-source contributors often share educational tools for altruistic reasons.", "collocations": "altruistic motive; altruistic behavior"},
    {"word": "ameliorate", "phonetic": "/əˈmiːliəreɪt/", "pos": "v.", "meaning": "改善；减轻", "meaning_en": "make something bad or unsatisfactory better", "source_sentence": "Targeted micro-scholarships help ameliorate financial pressure on rural students.", "collocations": "ameliorate conditions; ameliorate poverty"},
    {"word": "anachronism", "phonetic": "/əˈnækrənɪzəm/", "pos": "n.", "meaning": "时代错乱；过时之物", "meaning_en": "a thing belonging to a period other than that in which it exists", "source_sentence": "Rote memorization without context feels like an anachronism in the AI era.", "collocations": "historical anachronism"},
    {"word": "anomaly", "phonetic": "/əˈnɒməli/", "pos": "n.", "meaning": "异常；反常事物", "meaning_en": "something that deviates from what is standard, normal, or expected", "source_sentence": "Automated monitors flag any sudden latency anomaly in backend logs.", "collocations": "detect an anomaly; data anomaly"},
    {"word": "antithesis", "phonetic": "/ænˈtɪθəsɪs/", "pos": "n.", "meaning": "对立面；截然相反的事物", "meaning_en": "a person or thing that is the direct opposite of someone or something else", "source_sentence": "Passive scrolling is the antithesis of deliberate, active-recall study.", "collocations": "the exact antithesis of"},
    {"word": "arduous", "phonetic": "/ˈɑːrdʒuəs/", "pos": "adj.", "meaning": "艰巨的；费力的", "meaning_en": "involving or requiring strenuous effort; difficult and tiring", "source_sentence": "Preparing for both CET-6 and graduate entrance exams is an arduous journey.", "collocations": "arduous task; arduous process"},
    {"word": "ascertain", "phonetic": "/ˌæsərˈteɪn/", "pos": "v.", "meaning": "查明；弄清；确定", "meaning_en": "find something out for certain; make sure of", "source_sentence": "Scan the first sentence of each paragraph to ascertain the author's stance.", "collocations": "ascertain the facts; ascertain the cause"},
    {"word": "augur", "phonetic": "/ˈɔːɡər/", "pos": "v.", "meaning": "预示；兆示", "meaning_en": "portend a good or bad outcome", "source_sentence": "Rising accuracy on Reading C augurs well for a 600+ final score.", "collocations": "augur well for; augur ill"},
    {"word": "burgeon", "phonetic": "/ˈbɜːrdʒən/", "pos": "v.", "meaning": "迅速增长；萌芽", "meaning_en": "begin to grow or increase rapidly; flourish", "source_sentence": "A burgeoning ecosystem of AI study tools is reshaping university prep.", "collocations": "burgeoning demand; burgeoning industry"},
    {"word": "circumvent", "phonetic": "/ˌsɜːrkəmˈvent/", "pos": "v.", "meaning": "规避；绕过", "meaning_en": "find a way around an obstacle or rule", "source_sentence": "Good study habits never try to circumvent genuine comprehension.", "collocations": "circumvent regulations; circumvent an obstacle"},
    {"word": "corroborate", "phonetic": "/kəˈrɒbəreɪt/", "pos": "v.", "meaning": "证实；确证", "meaning_en": "confirm or give support to a statement, theory, or finding", "source_sentence": "Independent lab trials corroborated the team's breakthrough battery claim.", "collocations": "corroborate a claim; corroborating evidence"},
    {"word": "dichotomy", "phonetic": "/daɪˈkɒtəmi/", "pos": "n.", "meaning": "二分法；对立", "meaning_en": "a division or contrast between two completely opposite things", "source_sentence": "The article challenges the false dichotomy between speed and accuracy.", "collocations": "false dichotomy; sharp dichotomy"},
    {"word": "disseminate", "phonetic": "/dɪˈsemɪneɪt/", "pos": "v.", "meaning": "传播；散布（知识/信息）", "meaning_en": "spread information or ideas widely", "source_sentence": "Open-access journals disseminate scientific discoveries across borders.", "collocations": "disseminate information; disseminate knowledge"},
    {"word": "ephemeral", "phonetic": "/ɪˈfemərəl/", "pos": "adj.", "meaning": "短暂的；转瞬即逝的", "meaning_en": "lasting for a very short time", "source_sentence": "Crammed vocabulary is ephemeral unless reinforced by spaced intervals.", "collocations": "ephemeral trend; ephemeral fame"},
    {"word": "equivocal", "phonetic": "/ɪˈkwɪvəkl/", "pos": "adj.", "meaning": "模棱两可的；含糊的", "meaning_en": "open to more than one interpretation; uncertain", "source_sentence": "The survey produced equivocal results on fully remote university lectures.", "collocations": "equivocal response; equivocal evidence"},
    {"word": "extrapolate", "phonetic": "/ɪkˈstræpəleɪt/", "pos": "v.", "meaning": "推断；外推", "meaning_en": "extend the application of a conclusion to an unknown situation", "source_sentence": "Analysts extrapolate future exam scores from recent timed mock trends.", "collocations": "extrapolate from data"},
    {"word": "hegemony", "phonetic": "/hɪˈɡeməni/", "pos": "n.", "meaning": "霸权；主导地位", "meaning_en": "leadership or dominance, especially by one state or social group", "source_sentence": "Open-weight models are challenging the hegemony of closed AI platforms.", "collocations": "cultural hegemony; market hegemony"},
    {"word": "immutable", "phonetic": "/ɪˈmjuːtəbl/", "pos": "adj.", "meaning": "不可改变的；永恒的", "meaning_en": "unchanging over time or unable to be changed", "source_sentence": "Language proficiency is not an immutable trait; deliberate practice builds it.", "collocations": "immutable law; immutable record"},
    {"word": "mitigation", "phonetic": "/ˌmɪtɪˈɡeɪʃn/", "pos": "n.", "meaning": "缓解；减轻措施", "meaning_en": "the action of reducing the severity or seriousness of something", "source_sentence": "Flood mitigation infrastructure saved thousands of coastal homes.", "collocations": "risk mitigation; climate mitigation"},
    {"word": "paradigm", "phonetic": "/ˈpærədaɪm/", "pos": "n.", "meaning": "范式；典范；思维模式", "meaning_en": "a typical example or pattern of something; a conceptual framework", "source_sentence": "Interactive AI coaching represents a new paradigm in language learning.", "collocations": "paradigm shift; dominant paradigm"},
    {"word": "pragmatism", "phonetic": "/ˈpræɡmətɪzəm/", "pos": "n.", "meaning": "实用主义；务实精神", "meaning_en": "a practical approach to problems and affairs", "source_sentence": "Score-ROI planning applies pragmatism to limited pre-exam study hours.", "collocations": "guided by pragmatism"},
    {"word": "quintessential", "phonetic": "/ˌkwɪntɪˈsenʃl/", "pos": "adj.", "meaning": "典型的；精髓的", "meaning_en": "representing the most perfect or typical example of a quality or class", "source_sentence": "Tea culture remains a quintessential symbol of Chinese hospitality.", "collocations": "quintessential example"},
    {"word": "repercussion", "phonetic": "/ˌriːpərˈkʌʃn/", "pos": "n.", "meaning": "深远影响；后果；反响", "meaning_en": "an unintended consequence of an event or action, especially an unwelcome one", "source_sentence": "Neglecting listening practice has serious repercussions on total CET-6 scores.", "collocations": "far-reaching repercussions; economic repercussions"},
    {"word": "salient", "phonetic": "/ˈseɪliənt/", "pos": "adj.", "meaning": "显著的；突出的；最重要的", "meaning_en": "most noticeable or important", "source_sentence": "Highlight the three most salient points before drafting your essay body.", "collocations": "salient feature; salient point"},
]

CET6_WRITING_TRANS_WORDS: List[Dict[str, str]] = [
    {"word": "sustainable development", "phonetic": "/səˈsteɪnəbl dɪˈveləpmənt/", "pos": "n. phr.", "meaning": "可持续发展", "meaning_en": "economic development conducted without depletion of natural resources", "source_sentence": "China places green innovation at the heart of sustainable development.", "collocations": "promote sustainable development"},
    {"word": "cultural heritage", "phonetic": "/ˈkʌltʃərəl ˈherɪtɪdʒ/", "pos": "n. phr.", "meaning": "文化遗产", "meaning_en": "legacy of physical artifacts and intangible attributes of a society", "source_sentence": "Digital museums help preserve intangible cultural heritage for young generations.", "collocations": "intangible cultural heritage; preserve heritage"},
    {"word": "digital transformation", "phonetic": "/ˈdɪdʒɪtl ˌtrænsfərˈmeɪʃn/", "pos": "n. phr.", "meaning": "数字化转型", "meaning_en": "integration of digital technology into all areas of an organization", "source_sentence": "Traditional manufacturing is undergoing rapid digital transformation.", "collocations": "accelerate digital transformation"},
    {"word": "lifelong learning", "phonetic": "/ˈlaɪflɒŋ ˈlɜːrnɪŋ/", "pos": "n. phr.", "meaning": "终身学习", "meaning_en": "ongoing, voluntary pursuit of knowledge throughout life", "source_sentence": "In an AI-driven job market, lifelong learning is the best career insurance.", "collocations": "embrace lifelong learning"},
    {"word": "double-edged sword", "phonetic": "/ˌdʌbl edʒd ˈsɔːrd/", "pos": "n. phr.", "meaning": "双刃剑", "meaning_en": "something that has both favorable and unfavorable consequences", "source_sentence": "Generative AI acts as a double-edged sword for academic integrity.", "collocations": "prove to be a double-edged sword"},
    {"word": "bridge the gap", "phonetic": "/brɪdʒ ðə ɡæp/", "pos": "v. phr.", "meaning": "弥合差距；缩小鸿沟", "meaning_en": "reduce or eliminate a difference between two groups or levels", "source_sentence": "Online open courses help bridge the gap between rural and urban education.", "collocations": "bridge the digital gap"},
    {"word": "strike a balance", "phonetic": "/straɪk ə ˈbæləns/", "pos": "v. phr.", "meaning": "取得平衡；权衡", "meaning_en": "find a fair and sensible compromise between two opposing demands", "source_sentence": "Students must strike a balance between academic excellence and mental well-being.", "collocations": "strike a delicate balance between"},
    {"word": "carbon neutrality", "phonetic": "/ˈkɑːrbən njuːˈtræləti/", "pos": "n. phr.", "meaning": "碳中和", "meaning_en": "state of net-zero carbon dioxide emissions", "source_sentence": "Expanding solar and wind grids is vital for achieving carbon neutrality.", "collocations": "achieve carbon neutrality; carbon peaking"},
    {"word": "technological breakthrough", "phonetic": "/ˌteknəˈlɒdʒɪkl ˈbreɪkθruː/", "pos": "n. phr.", "meaning": "技术突破", "meaning_en": "a sudden, dramatic, and important discovery or advance in technology", "source_sentence": "Solid-state batteries represent a major technological breakthrough for EVs.", "collocations": "achieve a technological breakthrough"},
    {"word": "interpersonal skills", "phonetic": "/ˌɪntərˈpɜːrsənl skɪlz/", "pos": "n. phr.", "meaning": "人际交往能力", "meaning_en": "behaviors and tactics a person uses to interact effectively with others", "source_sentence": "Employers value strong interpersonal skills alongside technical competence.", "collocations": "hone interpersonal skills"},
    {"word": "public transportation", "phonetic": "/ˈpʌblɪk ˌtrænspɔːrˈteɪʃn/", "pos": "n. phr.", "meaning": "公共交通", "meaning_en": "buses, trains, and subways shared by the public", "source_sentence": "High-speed rail has transformed public transportation across China.", "collocations": "invest in public transportation"},
    {"word": "high-quality growth", "phonetic": "/haɪ ˈkwɒləti ɡroʊθ/", "pos": "n. phr.", "meaning": "高质量发展", "meaning_en": "economic expansion driven by innovation, efficiency, and sustainability", "source_sentence": "Innovation-driven industries are powering China's high-quality growth.", "collocations": "pursue high-quality growth"},
    {"word": "rural revitalization", "phonetic": "/ˈrʊrəl ˌriːˌvaɪtəlaɪˈzeɪʃn/", "pos": "n. phr.", "meaning": "乡村振兴", "meaning_en": "comprehensive strategy to modernize rural economy and living standards", "source_sentence": "E-commerce livestreaming has injected fresh momentum into rural revitalization.", "collocations": "advance rural revitalization"},
    {"word": "academic integrity", "phonetic": "/ˌækəˈdemɪk ɪnˈteɡrəti/", "pos": "n. phr.", "meaning": "学术诚信", "meaning_en": "commitment to honesty, trust, and fairness in scholarly work", "source_sentence": "Proper citation standards safeguard academic integrity in university research.", "collocations": "uphold academic integrity"},
    {"word": "mental resilience", "phonetic": "/ˈmentl rɪˈzɪliəns/", "pos": "n. phr.", "meaning": "心理韧性", "meaning_en": "capacity to adapt and recover quickly from stress or adversity", "source_sentence": "Regular exercise and peer support build lasting mental resilience.", "collocations": "cultivate mental resilience"},
    {"word": "mutual understanding", "phonetic": "/ˈmjuːtʃuəl ˌʌndərˈstændɪŋ/", "pos": "n. phr.", "meaning": "相互理解", "meaning_en": "shared sympathy and comprehension between two sides", "source_sentence": "International student exchanges deepen mutual understanding across cultures.", "collocations": "foster mutual understanding"},
    {"word": "pros and cons", "phonetic": "/proʊz ænd kɒnz/", "pos": "n. phr.", "meaning": "利弊；优缺点", "meaning_en": "the favorable and unfavorable factors or arguments", "source_sentence": "Before adopting a new policy, weigh its long-term pros and cons carefully.", "collocations": "weigh the pros and cons"},
    {"word": "exert a profound impact", "phonetic": "/ɪɡˈzɜːrt ə prəˈfaʊnd ˈɪmpækt/", "pos": "v. phr.", "meaning": "产生深远影响", "meaning_en": "have a deep and lasting effect on something", "source_sentence": "Mobile internet continues to exert a profound impact on higher education.", "collocations": "exert a profound impact on"},
    {"word": "pave the way for", "phonetic": "/peɪv ðə weɪ fɔːr/", "pos": "v. phr.", "meaning": "为……铺平道路", "meaning_en": "create conditions that allow something to happen or develop", "source_sentence": "Consistent CET-6 vocabulary mastery paves the way for academic reading fluency.", "collocations": "pave the way for future breakthroughs"},
    {"word": "take measures to", "phonetic": "/teɪk ˈmeʒərz tuː/", "pos": "v. phr.", "meaning": "采取措施以……", "meaning_en": "carry out concrete steps to achieve a goal or solve a problem", "source_sentence": "Authorities must take effective measures to protect personal data privacy.", "collocations": "take effective measures to"},
]

# Complete 570 headwords of Averil Coxhead's Academic Word List (AWL Sublists 1-10)
AWL_570_HEADWORDS: List[str] = [
    # Sublist 1 (60)
    "analyse", "approach", "area", "assess", "assume", "authority", "available", "benefit", "concept", "consist",
    "constitute", "context", "contract", "create", "data", "define", "derive", "distribute", "economy", "environment",
    "establish", "estimate", "evident", "export", "factor", "finance", "formula", "function", "identify", "income",
    "indicate", "individual", "interpret", "involve", "issue", "labour", "legal", "legislate", "major", "method",
    "occur", "percent", "period", "policy", "principle", "proceed", "process", "require", "research", "respond",
    "role", "section", "sector", "significant", "similar", "source", "specific", "structure", "theory", "vary",
    # Sublist 2 (60)
    "achieve", "acquire", "administrate", "affect", "appropriate", "aspect", "assist", "category", "chapter", "commission",
    "community", "complex", "compute", "conclude", "conduct", "consequent", "construct", "consume", "credit", "culture",
    "design", "distinct", "element", "equate", "evaluate", "feature", "final", "focus", "impact", "injure",
    "institute", "invest", "item", "journal", "maintain", "normal", "obtain", "participate", "perceive", "positive",
    "potential", "previous", "primary", "purchase", "range", "region", "regulate", "relevant", "reside", "resource",
    "restrict", "secure", "seek", "select", "site", "strategy", "survey", "text", "tradition", "transfer",
    # Sublist 3 (60)
    "alternative", "circumstance", "comment", "compensate", "component", "consent", "considerable", "constant", "constrain", "contribute",
    "convene", "coordinate", "core", "corporate", "correspond", "criteria", "deduce", "demonstrate", "document", "dominate",
    "emphasis", "ensure", "exclude", "framework", "fund", "illustrate", "immigrate", "imply", "initial", "instance",
    "interact", "justify", "layer", "link", "locate", "maximise", "minor", "negate", "outcome", "partner",
    "philosophy", "physical", "proportion", "publish", "react", "register", "rely", "remove", "scheme", "sequence",
    "sex", "shift", "specify", "sufficient", "task", "technical", "technique", "technology", "valid", "volume",
    # Sublist 4 (60)
    "access", "adequate", "annual", "apparent", "approximate", "attitude", "attribute", "civil", "code", "commit",
    "communicate", "concentrate", "confer", "contrast", "cycle", "debate", "despite", "dimension", "domestic", "emerge",
    "error", "ethnic", "goal", "grant", "hence", "hypothesis", "implement", "implicate", "impose", "integrate",
    "internal", "investigate", "job", "label", "mechanism", "obvious", "occupy", "option", "output", "overall",
    "parallel", "parameter", "phase", "predict", "principal", "prior", "professional", "project", "promote", "regime",
    "resolve", "retain", "series", "statistic", "status", "stress", "subsequent", "sum", "summary", "undertake",
    # Sublist 5 (60)
    "academy", "adjust", "alter", "amend", "aware", "capacity", "challenge", "clause", "compound", "conflict",
    "consult", "contact", "decline", "discrete", "draft", "enable", "energy", "enforce", "entity", "equivalent",
    "evolve", "expand", "expose", "external", "facilitate", "fundamental", "generate", "generation", "image", "liberal",
    "licence", "logic", "margin", "medical", "mental", "modify", "monitor", "network", "notion", "objective",
    "orient", "perspective", "precise", "prime", "psychology", "pursue", "ratio", "reject", "revenue", "stable",
    "style", "substitute", "sustain", "symbol", "target", "transit", "trend", "version", "welfare", "whereas",
    # Sublist 6 (60)
    "abstract", "accurate", "acknowledge", "aggregate", "allocate", "assign", "attach", "author", "bond", "brief",
    "capable", "cite", "cooperate", "discriminate", "display", "diverse", "domain", "edit", "enhance", "estate",
    "exceed", "expert", "explicit", "federal", "fee", "flexible", "furthermore", "gender", "ignorant", "incentive",
    "incidence", "incorporate", "index", "inhibit", "initiate", "input", "instruct", "intelligence", "interval", "lecture",
    "migrate", "minimum", "ministry", "motive", "neutral", "nevertheless", "overseas", "precede", "presume", "rational",
    "recover", "reveal", "scope", "subsidy", "tape", "trace", "transform", "transport", "underlie", "utilise",
    # Sublist 7 (60)
    "adapt", "adult", "advocate", "aid", "channel", "chemical", "classic", "comprehensive", "comprise", "confirm",
    "contrary", "convert", "couple", "decade", "definite", "deny", "differentiate", "dispose", "dynamic", "eliminate",
    "empirical", "equip", "extract", "file", "finite", "foundation", "globe", "grade", "guarantee", "hierarchy",
    "identical", "ideology", "infer", "innovate", "insert", "intervene", "isolate", "media", "mode", "paradigm",
    "phenomenon", "priority", "prohibit", "publication", "quote", "release", "reverse", "simulate", "sole", "somewhat",
    "submit", "successor", "survive", "thesis", "topic", "transmit", "ultimate", "unique", "visible", "voluntary",
    # Sublist 8 (60)
    "abandon", "accompany", "accumulate", "ambiguous", "append", "appreciate", "arbitrary", "automate", "bias", "chart",
    "clarify", "commodity", "complement", "conform", "contemporary", "contradict", "crucial", "currency", "denote", "detect",
    "deviate", "displace", "drama", "eventual", "exhibit", "exploit", "fluctuate", "guideline", "highlight", "implicit",
    "induce", "inevitable", "infrastructure", "inspect", "intense", "manipulate", "minimise", "nuclear", "offset", "paragraph",
    "plus", "practitioner", "predominant", "prospect", "radical", "random", "reinforce", "restore", "revise", "schedule",
    "tension", "terminate", "theme", "thereby", "uniform", "vehicle", "via", "virtual", "visual", "widespread",
    # Sublist 9 (60)
    "accommodate", "analogy", "anticipate", "assure", "attain", "behalf", "bulk", "cease", "coherent", "coincide",
    "commence", "compatible", "concurrent", "confine", "controversy", "converse", "device", "devote", "diminish", "distort",
    "duration", "erode", "ethic", "format", "founded", "inherent", "insight", "integral", "intermediate", "manual",
    "mature", "mediate", "medium", "military", "minimal", "mutual", "norm", "overlap", "passive", "portion",
    "preliminary", "protocol", "qualitative", "refine", "relax", "restrain", "revolution", "rigid", "route", "scenario",
    "sphere", "subordinate", "supplement", "suspend", "team", "temporary", "trigger", "unify", "violate", "vision",
    # Sublist 10 (30)
    "adjacent", "albeit", "assemble", "collapse", "colleague", "compile", "conceive", "convince", "depress", "encounter",
    "enormous", "forthcoming", "inclination", "integrity", "intrinsic", "invoke", "levy", "likewise", "nonetheless", "notwithstanding",
    "odd", "ongoing", "panel", "persist", "pose", "reluctant", "so-called", "straightforward", "undergo", "whereby",
]

AWL_RICH_GLOSSARY: Dict[str, Tuple[str, str, str]] = {
    "analyse": ("v.", "分析；剖析", "examine methodically and in detail"),
    "approach": ("n./v.", "方法；接近；处理", "a way of dealing with a situation or problem"),
    "assess": ("v.", "评估；评定", "evaluate or estimate the nature, ability, or quality of"),
    "assume": ("v.", "假设；承担", "suppose to be the case without proof"),
    "authority": ("n.", "权威；官方机构", "the power or right to give orders or make decisions"),
    "benefit": ("n./v.", "益处；使受益", "an advantage or profit gained from something"),
    "concept": ("n.", "概念；观念", "an abstract idea or general notion"),
    "constitute": ("v.", "构成；组成", "be a part of a whole; establish"),
    "context": ("n.", "语境；背景", "the circumstances that form the setting for an event or statement"),
    "derive": ("v.", "源于；推导", "obtain something from a specified source"),
    "distribute": ("v.", "分配；分布", "give a share or a unit of something to each recipient"),
    "establish": ("v.", "建立；确立；证实", "set up on a firm or permanent basis"),
    "estimate": ("v./n.", "估计；估算", "roughly calculate or judge the value or quantity of"),
    "evident": ("adj.", "明显的；显然的", "clearly seen or understood; obvious"),
    "factor": ("n.", "因素；要素", "a circumstance or influence that contributes to a result"),
    "identify": ("v.", "识别；确认", "establish or indicate who or what someone or something is"),
    "indicate": ("v.", "表明；指示", "point out; show"),
    "interpret": ("v.", "解释；口译；理解", "explain the meaning of information or actions"),
    "legislate": ("v.", "立法", "make or enact laws"),
    "method": ("n.", "方法；办法", "a particular procedure for accomplishing something"),
    "occur": ("v.", "发生；出现", "happen; take place"),
    "policy": ("n.", "政策；方针", "a course or principle of action adopted by an organization"),
    "principle": ("n.", "原则；原理", "a fundamental truth or proposition serving as a foundation"),
    "proceed": ("v.", "继续进行；前进", "begin or continue a course of action"),
    "require": ("v.", "需要；要求", "need for a particular purpose"),
    "research": ("n./v.", "研究；调查", "systematic investigation to establish facts and reach new conclusions"),
    "respond": ("v.", "回应；作出反应", "say or do something in reply"),
    "significant": ("adj.", "显著的；重要的", "sufficiently great or important to be worthy of attention"),
    "source": ("n.", "来源；出处", "a place, person, or thing from which something originates"),
    "specific": ("adj.", "具体的；特定的", "clearly defined or identified"),
    "structure": ("n./v.", "结构；构造", "the arrangement of and relations between the parts of something"),
    "theory": ("n.", "理论；学说", "a supposition or system of ideas intended to explain something"),
    "vary": ("v.", "变化；不同", "differ in size, amount, degree, or nature"),
    "acquire": ("v.", "获得；习得", "buy or obtain an asset, skill, or knowledge"),
    "appropriate": ("adj.", "恰当的；合适的", "suitable or proper in the circumstances"),
    "aspect": ("n.", "方面；层面", "a particular part or feature of something"),
    "category": ("n.", "类别；范畴", "a class or division of people or things"),
    "complex": ("adj.", "复杂的", "consisting of many different and connected parts"),
    "conclude": ("v.", "得出结论；结束", "arrive at a judgment or opinion by reasoning"),
    "consequent": ("adj.", "随之发生的；作为结果的", "following as a result or effect"),
    "distinct": ("adj.", "明显的；截然不同的", "recognizably different in nature from something else"),
    "evaluate": ("v.", "评价；评估", "form an idea of the amount, number, or value of"),
    "impact": ("n./v.", "影响；冲击", "a marked effect or influence"),
    "maintain": ("v.", "维持；坚持认为", "cause or enable a condition or state to continue"),
    "obtain": ("v.", "获得；取得", "get, acquire, or secure"),
    "perceive": ("v.", "感知；认为", "become aware of or interpret in a particular way"),
    "potential": ("adj./n.", "潜在的；潜力", "having the capacity to develop into something in the future"),
    "primary": ("adj.", "主要的；首要的", "of chief importance; principal"),
    "regulate": ("v.", "监管；调节", "control or maintain the rate or speed of a process"),
    "relevant": ("adj.", "相关的；切题的", "closely connected or appropriate to the matter at hand"),
    "restrict": ("v.", "限制；约束", "put a limit on; keep under control"),
    "strategy": ("n.", "策略；战略", "a plan of action designed to achieve a major aim"),
}


def _build_awl_items() -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    for idx, w in enumerate(AWL_570_HEADWORDS):
        sublist = min(10, (idx // 60) + 1)
        pos, zh, en = AWL_RICH_GLOSSARY.get(
            w,
            ("acad.", f"学术核心词 (AWL Sublist {sublist}) — 点击 AI Coach 查看详解", f"Academic Word List Sublist {sublist} headword"),
        )
        items.append(
            {
                "word": w,
                "pos": pos,
                "meaning": zh,
                "meaning_en": en,
                "phonetic": "",
                "source_sentence": f"In CET-6 academic reading, '{w}' frequently appears in Sublist {sublist} arguments.",
                "collocations": f"AWL Sublist {sublist}",
            }
        )
    return items


WORDBOOK_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "cet6_core",
        "deck_id": "cet6_core",
        "name": "CET-6 Official Syllabus Core",
        "source": "CET-6 High-Frequency Syllabus (Rich Curated)",
        "description": "50 high-frequency CET-6 core words with phonetics, Chinese + English meanings, collocations, and exam sentences.",
        "items": CET6_CORE_WORDBOOK + CET6_CORE_EXTRA,
    },
    {
        "id": "awl_academic",
        "deck_id": "awl_academic",
        "name": "Academic Word List (AWL · Full 570)",
        "source": "Averil Coxhead AWL Sublists 1–10",
        "description": "All 570 classic university academic headwords heavily tested in CET-6 Reading C & Writing. Load 50 at a time or all at once.",
        "items": _build_awl_items(),
    },
    {
        "id": "oxford_b2_c1",
        "deck_id": "oxford_b2_c1",
        "name": "Oxford B2–C1 Core",
        "source": "CEFR B2–C1 Upper-Intermediate / Advanced",
        "description": "30 high-value B2–C1 words tailored for pushing CET-6 scores from 460 to 600+.",
        "items": OXFORD_B2_C1_WORDS,
    },
    {
        "id": "toefl_ielts",
        "deck_id": "toefl_ielts",
        "name": "TOEFL / IELTS Academic Essentials",
        "source": "Advanced Academic & 600+ Push",
        "description": "25 high-impact academic verbs & adjectives for top-band CET-6 Reading C and essay sophistication.",
        "items": TOEFL_IELTS_WORDS,
    },
    {
        "id": "cet6_writing_trans",
        "deck_id": "cet6_writing_trans",
        "name": "CET-6 Writing & Translation Power Pack",
        "source": "CET-6 Essay & Chinese-English Translation",
        "description": "20 must-have essay & translation phrases (AI, sustainability, cultural heritage, rural revitalization).",
        "items": CET6_WRITING_TRANS_WORDS,
    },
]

# Register book deck metadata so list_decks displays clean names
for _wb in WORDBOOK_CATALOG:
    DECK_META.setdefault(
        _wb["deck_id"],
        {"name": _wb["name"], "description": _wb["description"]},
    )


def get_wordbook_by_id(book_id: str) -> Optional[Dict[str, Any]]:
    return next((wb for wb in WORDBOOK_CATALOG if wb["id"] == book_id), None)


def get_wordbook_words(book_id: str, limit: int = 0) -> Dict[str, Any]:
    wb = get_wordbook_by_id(book_id)
    if not wb:
        raise ValueError(f"Unknown wordbook: {book_id}")
    items = wb["items"]
    selected = items[:limit] if limit and limit > 0 else items
    words = [
        {
            "word": str(item.get("word") or "").strip(),
            "pos": str(item.get("pos") or ""),
            "meaning": str(item.get("meaning") or ""),
            "meaning_en": str(item.get("meaning_en") or ""),
            "phonetic": str(item.get("phonetic") or ""),
            "example": str(item.get("source_sentence") or ""),
        }
        for item in selected
        if str(item.get("word") or "").strip()
    ]
    return {
        "book_id": wb["id"],
        "deck_id": wb["deck_id"],
        "name": wb["name"],
        "source": wb["source"],
        "total_words": len(items),
        "words": words,
    }


def list_wordbooks(conn: sqlite3.Connection, user_id: str) -> List[Dict[str, Any]]:
    existing = {
        str(r["word"]).strip().lower()
        for r in conn.execute("SELECT word FROM vocab_cards WHERE user_id = ?", (user_id,)).fetchall()
    }
    out: List[Dict[str, Any]] = []
    for wb in WORDBOOK_CATALOG:
        items = wb["items"]
        loaded = sum(1 for item in items if item["word"].strip().lower() in existing)
        out.append(
            {
                "id": wb["id"],
                "deck_id": wb["deck_id"],
                "name": wb["name"],
                "source": wb["source"],
                "description": wb["description"],
                "total_words": len(items),
                "loaded_count": loaded,
                "remaining_count": max(0, len(items) - loaded),
            }
        )
    return out


def load_wordbook(
    conn: sqlite3.Connection,
    user_id: str,
    book_id: str,
    batch_size: int = 50,
) -> Dict[str, Any]:
    wb = next((b for b in WORDBOOK_CATALOG if b["id"] == book_id), None)
    if not wb:
        raise ValueError(f"Unknown wordbook: {book_id}")
    existing = {
        str(r["word"]).strip().lower()
        for r in conn.execute("SELECT word FROM vocab_cards WHERE user_id = ?", (user_id,)).fetchall()
    }
    pending = [item for item in wb["items"] if item["word"].strip().lower() not in existing]
    to_load = pending if batch_size <= 0 else pending[:batch_size]
    added = 0
    for item in to_load:
        create_flashcard(
            conn,
            user_id=user_id,
            word=item["word"],
            meaning=item.get("meaning", ""),
            meaning_en=item.get("meaning_en", ""),
            phonetic=item.get("phonetic", ""),
            pos=item.get("pos", ""),
            source_sentence=item.get("source_sentence", ""),
            collocations=item.get("collocations", ""),
            roots_affixes=item.get("roots_affixes", ""),
            confusable_words=item.get("confusable_words", ""),
            mnemonic=item.get("mnemonic", ""),
            section=wb["deck_id"],
            deck_id=wb["deck_id"],
        )
        added += 1
    remaining = max(0, len(pending) - added)
    return {
        "book_id": book_id,
        "book_name": wb["name"],
        "deck_id": wb["deck_id"],
        "added": added,
        "remaining": remaining,
        "total_words": len(wb["items"]),
    }


def _strip_html(raw: str) -> str:
    txt = re.sub(r"<br\s*/?>", " ", raw or "", flags=re.IGNORECASE)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"\[sound:[^\]]+\]", "", txt)
    return re.sub(r"\s+", " ", html.unescape(txt)).strip()


def _decode_bytes(raw: bytes) -> Tuple[str, str]:
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8-replace"


def _parse_apkg(raw: bytes) -> List[Dict[str, str]]:
    cards: List[Dict[str, str]] = []
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        db_name = next(
            (n for n in ("collection.anki21", "collection.anki2") if n in zf.namelist()),
            None,
        )
        if not db_name:
            raise ValueError("Invalid Anki .apkg archive (missing collection.anki2/anki21)")
        with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as tmp:
            tmp.write(zf.read(db_name))
            tmp_path = tmp.name
        try:
            ac = sqlite3.connect(tmp_path)
            try:
                rows = ac.execute("SELECT flds FROM notes LIMIT 5000").fetchall()
            finally:
                ac.close()
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    for (flds,) in rows:
        parts = [_strip_html(p) for p in str(flds or "").split("\x1f")]
        word = parts[0].strip() if len(parts) > 0 else ""
        meaning = parts[1].strip() if len(parts) > 1 else ""
        sentence = parts[2].strip() if len(parts) > 2 else ""
        phonetic = parts[3].strip() if len(parts) > 3 else ""
        if word:
            cards.append(
                {
                    "word": word[:120],
                    "meaning": meaning[:400],
                    "source_sentence": sentence[:500],
                    "phonetic": phonetic[:80],
                }
            )
    return cards


def _parse_json_cards(text: str) -> List[Dict[str, str]]:
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("cards") or data.get("words") or data.get("items") or []
    if not isinstance(data, list):
        raise ValueError("JSON must be a list of word objects or contain a 'cards'/'words' array")
    out: List[Dict[str, str]] = []
    for item in data[:5000]:
        if isinstance(item, str) and item.strip():
            out.append({"word": item.strip(), "meaning": ""})
        elif isinstance(item, dict):
            w = str(item.get("word") or item.get("term") or item.get("front") or "").strip()
            if not w:
                continue
            out.append(
                {
                    "word": w[:120],
                    "meaning": str(item.get("meaning") or item.get("definition") or item.get("back") or "").strip()[:400],
                    "source_sentence": str(item.get("source_sentence") or item.get("sentence") or item.get("example") or "").strip()[:500],
                    "phonetic": str(item.get("phonetic") or item.get("ipa") or "").strip()[:80],
                    "pos": str(item.get("pos") or "").strip()[:30],
                }
            )
    return out


def _parse_delimited_text(text: str) -> List[Dict[str, str]]:
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        return []
    sample = "\n".join(lines[:10])
    delimiter = "\t" if "\t" in sample else (";" if sample.count(";") > sample.count(",") else ",")
    cards: List[Dict[str, str]] = []

    if delimiter == "," and not any("," in ln for ln in lines[:5]):
        # Plain text wordlist: "word - meaning" or "word : meaning" or one word per line
        for ln in lines[:5000]:
            m = re.split(r"\s+[-–—:]\s+|\s{2,}", ln.strip(), maxsplit=1)
            word = _strip_html(m[0])
            meaning = _strip_html(m[1]) if len(m) > 1 else ""
            if word and word.lower() not in ("word", "term", "vocabulary"):
                cards.append({"word": word[:120], "meaning": meaning[:400]})
        return cards

    reader = csv.reader(io.StringIO("\n".join(lines)), delimiter=delimiter)
    for idx, row in enumerate(reader):
        if idx >= 5000 or not row:
            continue
        word = _strip_html(row[0])
        if not word:
            continue
        if idx == 0 and word.lower() in ("word", "term", "vocabulary", "front", "english"):
            continue
        cards.append(
            {
                "word": word[:120],
                "meaning": _strip_html(row[1])[:400] if len(row) > 1 else "",
                "source_sentence": _strip_html(row[2])[:500] if len(row) > 2 else "",
                "phonetic": _strip_html(row[3])[:80] if len(row) > 3 else "",
                "pos": _strip_html(row[4])[:30] if len(row) > 4 else "",
            }
        )
    return cards


def import_flashcard_file(
    conn: sqlite3.Connection,
    user_id: str,
    filename: str,
    raw_bytes: bytes,
    deck_id: str = "custom",
) -> Dict[str, Any]:
    fname = (filename or "import.txt").lower()
    detected_format = "text"
    detected_encoding = "binary"

    if fname.endswith(".apkg") or zipfile.is_zipfile(io.BytesIO(raw_bytes)):
        detected_format = "anki_apkg"
        parsed = _parse_apkg(raw_bytes)
    else:
        text, detected_encoding = _decode_bytes(raw_bytes)
        if fname.endswith(".json") or text.lstrip().startswith(("[", "{")):
            detected_format = "json"
            parsed = _parse_json_cards(text)
        else:
            detected_format = "tsv" if "\t" in text[:1000] else ("csv" if fname.endswith(".csv") else "txt")
            parsed = _parse_delimited_text(text)

    if not parsed:
        raise ValueError("No valid words found in the uploaded file.")

    existing = {
        str(r["word"]).strip().lower()
        for r in conn.execute("SELECT word FROM vocab_cards WHERE user_id = ?", (user_id,)).fetchall()
    }
    added = 0
    skipped_duplicates = 0
    for item in parsed:
        key = item["word"].strip().lower()
        if not key:
            continue
        if key in existing:
            skipped_duplicates += 1
            # Still enrich missing metadata via create_flashcard
            create_flashcard(
                conn,
                user_id=user_id,
                word=item["word"],
                meaning=item.get("meaning", ""),
                source_sentence=item.get("source_sentence", ""),
                phonetic=item.get("phonetic", ""),
                pos=item.get("pos", ""),
                section="custom",
                deck_id=deck_id or "custom",
            )
            continue
        create_flashcard(
            conn,
            user_id=user_id,
            word=item["word"],
            meaning=item.get("meaning", ""),
            source_sentence=item.get("source_sentence", ""),
            phonetic=item.get("phonetic", ""),
            pos=item.get("pos", ""),
            section="custom",
            deck_id=deck_id or "custom",
        )
        existing.add(key)
        added += 1

    return {
        "imported": added,
        "skipped_duplicates": skipped_duplicates,
        "total_parsed": len(parsed),
        "format": detected_format,
        "encoding": detected_encoding,
        "deck_id": deck_id or "custom",
    }
