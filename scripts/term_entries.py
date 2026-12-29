"""Public editorial index only. Keep private sources, user text and drafts out of this repository."""
from typing import NamedTuple

class Entry(NamedTuple):
    key: str
    name: str
    han: str
    reading: str
    group: str
    aliases: str
    question: str
    note: str
    post: str
    heading: str  # existing heading text, or #anchor for an existing destination
    episode: str
    refs: tuple
    related: tuple = ()
    check: tuple = ()  # question, choices, correct index, explanation
    ask: str = ""

WHO = "https://www.who.int/publications/i/item/9789240042322"
MESH = "https://www.ncbi.nlm.nih.gov/mesh/"
NIH = "https://www.nccih.nih.gov/health/"
HKO = "https://www.hko.gov.hk/en/gts/time/24solarterms.htm"
UC = "https://www.ucpress.edu/books/huang-di-nei-jing-"
IEP = "https://iep.utm.edu/wuxing/"

def who(location):
    return ("WHO · TCM terminology, 2022", "Download the book and find " + location, WHO)

def mesh(number, label):
    return ("US National Library of Medicine", "MeSH D" + number + " · " + label, MESH + "68" + number)

def solar(label):
    return ("Hong Kong Observatory", "Table 1 · " + label, HKO)

def nih(slug, name):
    return ("NIH · NCCIH", name, NIH + slug)

DIRECTORY = (
    ("WHO · Chinese medicine", "Find an English term in the 2022 terminology book", WHO),
    ("US National Library of Medicine", "Search medical subject headings in MeSH", MESH),
    ("NIH · NCCIH", "Read about research and safety", NIH+"traditional-chinese-medicine-what-you-need-to-know"),
    ("Hong Kong Observatory", "Compare all 24 solar terms", HKO),
    ("Stanford · Confucian thought", "Confucius · scholarly overview", "https://plato.stanford.edu/entries/confucius/"),
    ("Stanford · Buddhism", "Chan Buddhism · scholarly overview", "https://plato.stanford.edu/entries/buddhism-chan/"),
    ("Stanford · Daoism", "Daoism · scholarly overview", "https://plato.stanford.edu/entries/daoism/"),
)

ENTRIES = (
    Entry("qi","Qi","气","qì","Foundations","氣|qi4|ch'i|chi|vital energy|life force",
          "Why keep the word qi?",
          "Read the sentence once with qi and again with “energy.” What changes? The WHO entry keeps the Chinese name. Our essay explores what the English analogy leaves out.",
          "03","&#9670; The Word Everyone Uses and Nobody Explains","04",
          (who("entry 224 · Qi · p. 19"),mesh("019413","Qi")),("extraordinary","wei-qi"),
          ("Which word appears in the name of the eight extraordinary vessels?",("Qì · the medical term","Qí · extraordinary"),1,"The rising tone in qí points to a different character. Follow the link to Extraordinary vessels to compare the two readings.")),
    Entry("yin-yang","Yin and yang","阴阳","yīn yáng","Foundations","陰陽|yin-yang|yinyang|yin & yang|yin|yang",
          "Why does the spelling change?",
          "In a sentence you may see “yin and yang.” WHO entry 3 uses a dash. In the journal, follow the seesaw example and look at how the two sides change together.",
          "16","The Seesaw That Only Works When Both Sides Move","01",
          (who("entry 3 · Yin–yang · p. 1"),mesh("016709","Yin-Yang")),("five-phases","qi")),
    Entry("inner-classic","Huangdi Neijing","黄帝内经","Huángdì Nèijīng","Texts","黃帝內經|huang di nei jing|neijing|nei jing|inner classic|yellow emperor's inner classic|the yellow emperor's inner classic|yellow emperor",
          "Which part of the Inner Classic am I reading?",
          "Look for the second name in the citation. Suwen and Lingshu identify different texts. Compare their English titles below, then check how the two titles appear together in our article.",
          "50","What is the difference between the Suwen and the Lingshu?","13",
          (("University of California Press","Su Wen · Unschuld and Tessenow",UC+"su-wen/hardcover"),("University of California Press","Ling Shu · Unschuld",UC+"ling-shu/hardcover")),("suwen","lingshu"),
          ("Which title would you look up for Basic Questions?",("Suwen","Lingshu"),0,"Basic Questions appears in the subtitle of the Su Wen translation published by UC Press.")),
    Entry("major-snow","Major Snow","大雪","dà xuě","Calendar","daxue|da xue|heavy snow|255 degrees|255°",
          "Why does the observatory say Heavy Snow?",
          "Follow the number rather than the adjective. Our article calls the solar term Major Snow. At 255° the observatory lists Heavy Snow. Both names point to the same place in the calendar.",
          "78","#translation","28",(solar("Heavy Snow · 255°"),),("dongzhi","autumn"),
          ("Which English name will you find at 255° in Table 1?",("Heavy Snow","Light Snow"),0,"Heavy Snow appears at 255°. Light Snow is the earlier term at 240°."),"translation"),
    Entry("five-phases","Five phases","五行","wǔ xíng","Foundations","wuxing|wu xing|five elements|five agents|5 elements|5 phases",
          "Are five elements and five phases separate lists?",
          "Both English names lead to wuxing. When you revisit the garden in our essay, notice how the author uses the relationships between the five to tell the story.",
          "17","Your Body Is a Garden, Not a Label","06",
          (who("entry 28 · Five elements / Five phases · p. 3"),("Internet Encyclopedia of Philosophy","Wuxing · intellectual history",IEP)),("yin-yang",)),
    Entry("suwen","Suwen","素问","sù wèn","Texts","素問|su wen|basic questions|plain questions",
          "Where does Basic Questions come from?",
          "The UC Press edition keeps Su Wen in its title and gives Basic Questions in the subtitle. The journal joins the two syllables as Suwen. Try both spellings in a library catalogue.",
          "50","The Suwen Gives You the Worldview","13",
          (("University of California Press","Su Wen · ISBN 9780520266988",UC+"su-wen/hardcover"),),("lingshu","inner-classic")),
    Entry("lingshu","Lingshu","灵枢","líng shū","Texts","靈樞|ling shu|spiritual pivot",
          "How do I find the Spiritual Pivot?",
          "The journal uses Spiritual Pivot as an English gloss. The UC Press catalogue uses Ling Shu. Checking the title and translator will help you identify the edition.",
          "50","The Lingshu Gives You the Map and the Craft","13",
          (("University of California Press","Ling Shu · ISBN 9780520292253",UC+"ling-shu/hardcover"),),("suwen","fluids")),
    Entry("fluids","Jin and ye","津液","jīn yè","Foundations","jinye|jin ye|jin & ye|jin|ye|body fluids|thin fluids|thick fluids|津|液",
          "Why do two words sometimes become one?",
          "In our reading of the Lingshu, watch for the switch between jin and ye as a pair and jinye as a collective term. Compare the collective term in WHO entry 226 with the separate entries 248 and 249.",
          "79","#how-modern-terminology-handles-the-pair","30",
          (who("entries 226, 248 and 249 · pp. 20–22"),),("lingshu",)),
    Entry("wei-qi","Wei qi","卫气","wèi qì","Foundations","衛氣|weiqi|defensive qi|wei-defensive qi",
          "How do I find wei qi in an English index?",
          "Try the phrase “defensive qi.” The WHO heading also retains wei. Our essay looks at how the expression works in a passage about the body’s surface.",
          "76","Wei Qi without turning it into immunology","25",(who("entry 240 · Wei-defensive qi · p. 21"),),("qi",)),
    Entry("extraordinary","Extraordinary vessels","奇经八脉","qí jīng bā mài","Foundations","奇經八脈|奇|qí|qi2|qi jing ba mai|eight extraordinary vessels|eight vessels|8 extraordinary vessels",
          "Does the first syllable mean qi?",
          "Look at the rising tone in qí. Here it means “extraordinary.” Our essay traces how the eight vessels got their name. The MeSH link covers the broader subject of meridians.",
          "60",'Why "Extraordinary"',"",(mesh("016740","Meridians · broader subject"),),("qi","meridians")),
    Entry("meridians","Meridians","经络","jīng luò","Foundations","經絡|jingluo|jing luo|channels and collaterals|meridian",
          "Why does an article about meridians begin with weaving?",
          "The essay starts with warp threads. Follow that image into the English term, then compare how a medical library files material on this subject.",
          "48","What's in a Name? From Warp Threads to Meridians","12",(mesh("016740","Meridians"),),("extraordinary","acupuncture")),
    Entry("dongzhi","Winter solstice","冬至","dōng zhì","Calendar","dongzhi|dong zhi|winter chart|81 petals|nine nines|270 degrees",
          "Why might two calendars show different dates?",
          "The observatory locates the solstice at 270°. Our article looks at how a single instant can fall on different local dates and how a family might choose its first petal.",
          "80","#first-petal","29",(solar("Winter Solstice · 270°"),),("major-snow",),(),"first-petal"),
    Entry("autumn","Beginning of Autumn","立秋","lì qiū","Calendar","liqiu|li qiu|autumn commences|start of autumn",
          "How can autumn begin in the heat of summer?",
          "The solar term marks a point in the year. Look for Autumn Commences in the table, then return to the story of pears on a hot day.",
          "44","When Autumn Begins in the Middle of Summer","11",(solar("Autumn Commences · 135°"),),("major-snow",)),
    Entry("acupuncture","Acupuncture","针刺","zhēn cì","Practices","針刺|zhen ci|zhenci|needling",
          "Where can I check a claim about acupuncture?",
          "Start with the question raised by the article. The NIH overview separates research on individual conditions and includes a section on safety.",
          "51","The Tug: What a Needle Does to Tissue","14",(nih("acupuncture-effectiveness-and-safety","Acupuncture · effectiveness and safety"),),("meridians",)),
    Entry("cupping","Cupping","拔罐","bá guàn","Practices","ba guan|baguan|cupping therapy",
          "Where else does the word cupping appear?",
          "The field note follows the practice across cultures. Use the NIH overview for a separate look at evidence and safety.",
          "fn05","Not Just a Chinese Thing","15",(nih("cupping","Cupping · research and safety"),),("moxa",)),
    Entry("moxa","Moxibustion","艾灸","ài jiǔ","Practices","ai jiu|aijiu|moxa|mugwort",
          "What should I look up in a medical library?",
          "Mugwort is the plant. The story calls the prepared material moxa. To look up the practice in a medical library, try the subject heading Moxibustion.",
          "46","Mugwort, Moxa, and the Two Halves of Zhenjiu","10",(mesh("009071","Moxibustion"),),("mencius",)),
    Entry("mencius","Mencius","孟子","Mèngzǐ","Texts","meng zi|mengzi|li lou|li lou shang|4a.9|mugwort",
          "Why does Mencius mention mugwort?",
          "Our essay quotes a line about aged mugwort. Read the comparison in context in Robert Eno’s translation of Mencius, section 4A.9. What is Mencius asking rulers to consider?",
          "56","What the Classics Describe vs. What the Lab Measures","",
          (("Indiana University Libraries","Mencius · Robert Eno · 4A.9","https://scholarworks.iu.edu/dspace/items/3b2ff74d-1038-4db6-86aa-715a4d5fbacd"),),("moxa",)),
)
