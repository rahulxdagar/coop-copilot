"""Finds the skills that a posting names.

Only a fixed list of names counts, so the same words always give the same answer, and each answer can be shown
in the posting. Who has which skill is not decided here, see fit.py.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from functools import cache

from coop.models import Posting


class Kind(StrEnum):
    SOFTWARE = "software"
    DATA = "data"
    AI = "ai"
    ANY = "any"
    """Used in all three, so it does not say what kind of job it is."""
    OTHER = "other"
    """The core of a different job, such as chip design. Not having it matters more."""


@dataclass(frozen=True, slots=True)
class Skill:
    name: str
    kind: Kind
    in_title: bool
    words: str
    """As the posting writes it, so that the app can mark it."""


# Name: other ways to write it. Upper and lower case are the same, unless the name is in _EXACT. Dashes,
# slashes and spaces are the same too, so "front end" also finds "front-end".
_NAMES: dict[Kind, dict[str, str]] = {
    Kind.ANY: {
        "Python": "",
        "Git": "github, gitlab, version control",
        "Agile": "scrum, kanban, jira",
        "Linux": "unix, bash, shell scripting",
        "Jupyter": "jupyter notebook, jupyter notebooks",
        "Algorithms": ("data structures, algorithms and data structures, data structures and algorithms"),
    },
    Kind.SOFTWARE: {
        "Software development": (
            "software engineering, software engineer, software developer, software developers, "
            "software engineers, software design, développement logiciel, développeur, "
            "développeuse, génie logiciel, software applications, software solutions, application "
            "development, application developer, sdlc"
        ),
        "Java": "",
        "Spring Boot": "spring, spring framework",
        "C#": "c sharp",
        ".NET": "asp.net, .net core, entity framework, dotnet",
        "TypeScript": "",
        "JavaScript": "ecmascript",
        "React": "react.js, reactjs",
        "Next.js": "nextjs",
        "Angular": "angularjs, angular.js",
        "Vue": "vue.js, vuejs",
        "Node.js": "nodejs, express.js",
        "HTML and CSS": "html, css, html5, css3, tailwind, bootstrap",
        "Front end": (
            "frontend, user interfaces, web development, web applications, web application, web "
            "developer, web apps"
        ),
        "Back end": "backend, server side",
        "Full stack": "fullstack",
        "REST APIs": (
            "rest, restful, rest api, api, apis, web services, openapi, fastapi, flask, django, "
            "api development"
        ),
        "GraphQL": "",
        "Microservices": "microservice, distributed systems, distributed system",
        "Docker": "containers, containerization, containerized",
        "Kubernetes": "k8s, helm, aks, eks, gke",
        "Terraform": "infrastructure as code, iac, cloudformation, bicep, ansible",
        "CI/CD": (
            "continuous integration, continuous delivery, continuous deployment, jenkins, github "
            "actions, azure devops, build pipelines"
        ),
        "DevOps": "site reliability, sre, devsecops",
        "Cloud": ("cloud computing, cloud native, cloud services, cloud infrastructure, cloud platforms"),
        "AWS": "amazon web services, lambda, dynamodb",
        "Azure": "microsoft azure",
        "Google Cloud": "gcp, google cloud platform",
        "Observability": "opentelemetry, grafana, prometheus, datadog, splunk, new relic",
        "Software testing": (
            "testing, unit tests, unit testing, automated tests, automated testing, test "
            "automation, integration tests, test cases, tdd, test driven, junit, pytest, jest, "
            "cypress, selenium, playwright, quality assurance, qa, software test, developer in "
            "test, test engineer"
        ),
        "Kafka": "event hubs, rabbitmq, message queues",
        "Redis": "",
        "Swift": "swiftui, ios",
        "Android": "",
        "Kotlin": "",
        "Mobile apps": (
            "mobile app, mobile applications, mobile application, mobile development, react native, flutter"
        ),
        "Go": "golang",
        "Rust": "",
        "C++": "c/c++",
        "C": "",
        "PHP": "laravel",
        "Ruby": "ruby on rails, rails",
        "Scala": "",
        "Code reviews": "code review, clean code, pull requests, debugging",
        "Object-oriented design": ("object oriented, oop, object oriented programming, design patterns"),
        "SAP": "abap, sap s/4hana, s/4hana",
        "Low-code tools": ("power apps, power automate, power platform, low code, no code"),
    },
    Kind.DATA: {
        "SQL": "t-sql, tsql, pl/sql, sql server, mysql",
        "PostgreSQL": "postgres",
        "NoSQL": "mongodb, cosmos db, cassandra",
        "Databases": "database, relational databases, base de données, bases de données",
        "Data analysis": (
            "data analytics, analytics, data analyst, data analysts, analyze data, analyse data, "
            "analyzing data, data insights, analyse de données, data driven insights, analyste de "
            "données"
        ),
        "Data engineering": (
            "data engineer, data pipeline, data pipelines, data infrastructure, data platform, "
            "data platforms, data integration, big data, ingénierie de données"
        ),
        "ETL": "elt, data factory, dbt, airflow, ssis",
        "Spark": "pyspark, apache spark, hadoop",
        "Databricks": "delta lake",
        "Snowflake": "",
        "Data warehouse": (
            "data warehousing, data warehouses, data lake, data lakes, lakehouse, bigquery, "
            "redshift, microsoft fabric, synapse"
        ),
        "Data modelling": "data modeling, data model, data models, dimensional modeling",
        "Data quality": "data governance, data validation, data cleaning, data cleansing",
        "Power BI": "powerbi, dax",
        "Tableau": "looker, qlik",
        "Dashboards": (
            "dashboard, data visualization, data visualizations, data visualisation, "
            "visualizations, tableaux de bord, business intelligence, reporting tools"
        ),
        "Excel": "microsoft excel, ms excel, pivot tables, spreadsheets",
        "pandas": "numpy, scipy, polars",
        "Statistics": (
            "statistical, statistical analysis, statistical modeling, statistical models, "
            "regression, hypothesis testing, econometrics, a/b testing"
        ),
        "Data science": "data scientist, data scientists, science des données",
        "R": "rstudio",
        "SAS": "",
        "Forecasting": "time series",
    },
    Kind.AI: {
        "Machine learning": (
            "ml, apprentissage automatique, machine learning models, ml models, predictive "
            "models, predictive modeling"
        ),
        "AI": (
            "artificial intelligence, ia, intelligence artificielle, ai/ml, ai solutions, ai "
            "powered, applied ai"
        ),
        "Deep learning": "neural networks, neural network, transformers",
        "Generative AI": "genai, gen ai, ai générative",
        "LLMs": (
            "llm, large language models, large language model, language models, foundation "
            "models, gpt, openai, hugging face"
        ),
        "AI agents": (
            "ai agent, agentic, agentic ai, agentic systems, autonomous agents, multi agent, llm "
            "agents, agentic workflows, mcp, model context protocol"
        ),
        "RAG": (
            "retrieval augmented generation, vector database, vector databases, vector search, "
            "embeddings, semantic search"
        ),
        "LangChain": "langgraph, llamaindex, semantic kernel",
        "Prompt engineering": "prompt design, prompting",
        "Fine-tuning": "lora, post training, finetuning",
        "PyTorch": "",
        "TensorFlow": "keras",
        "scikit-learn": "sklearn, xgboost, lightgbm",
        "MLOps": "mlflow, model deployment, model serving, vllm, ml infrastructure",
        "Model evaluation": "evaluation frameworks, evals, benchmarking models, ai evaluation",
        "Reinforcement learning": "rlhf, imitation learning",
        "NLP": "natural language processing, natural language",
        "Computer vision": "opencv, image processing, image recognition, vision language",
        "Anomaly detection": "",
        "AI coding tools": ("cursor, ai coding, ai assisted development"),
    },
    Kind.OTHER: {
        "Embedded systems": (
            "embedded, embedded software, embedded c, embedded programming, embedded development, "
            "embedded engineering, embedded operating systems, firmware, microcontroller, "
            "microcontrollers, rtos, real time operating systems, bare metal, device drivers, "
            "device driver, embedded linux, autosar, can bus"
        ),
        "Chip design": (
            "verilog, systemverilog, vhdl, fpga, fpgas, rtl, asic, asics, soc, vlsi, silicon, "
            "uvm, post silicon, pre silicon, custom silicon, silicon validation, digital logic"
        ),
        "Electronics": (
            "circuit design, circuits, pcb, schematics, oscilloscope, oscilloscopes, power "
            "electronics, hardware design, hardware engineering, hardware engineer, analog, rf, "
            "electrical, electrical engineering, hardware"
        ),
        "GPU programming": (
            "cuda, opencl, vulkan, directx, opengl, gpu architecture, gpu programming, shaders"
        ),
        "Compilers": "compiler, llvm, mlir",
        "Robotics": (
            "robot, robots, ros, ros2, slam, gazebo, motion planning, control systems, control "
            "theory, kinematics, mechatronics"
        ),
        "MATLAB": "simulink, labview",
        "Mechanical design": (
            "solidworks, autocad, cad software, cad tools, mechanical, mechanical engineering, "
            "catia, revit, bim, 3d printing, manufacturing"
        ),
        "Civil engineering": (
            "construction, civil, infrastructure projects, structural engineering, watermain, "
            "watermains, geotechnical, land surveying, infrastructures"
        ),
        "Industrial control": "plc, scada, hmi, industrial automation",
        "Network engineering": (
            "networking, ccna, cisco, routers, network engineer, tcp/ip, network infrastructure, "
            "network administration, computer networks, networking concepts, networking "
            "protocols, network protocols, 5g"
        ),
        "IT support": (
            "help desk, helpdesk, service desk, desktop support, technical support, end user "
            "support, hardware and software support, active directory, support aux usagers, "
            "soutien technique, soutien informatique, user support"
        ),
        "Cybersecurity": (
            "cyber security, cyber, information security, security analyst, security operations, "
            "soc analyst, siem, vulnerability management, penetration testing, threat detection, "
            "incident response, cybersécurité, nist, threat intelligence, security controls"
        ),
        "Salesforce": "apex, visualforce, servicenow, workday hcm, oracle hcm",
        "Trading and pricing": (
            "derivatives, options pricing, quantitative finance, quantitative research, portfolio "
            "management, stochastic calculus, quantitative trading, actuarial"
        ),
        "Accounting": (
            "financial statements, bookkeeping, cpa, tax, financial reporting, journal entries, "
            "audit, finance"
        ),
        "Game development": "unity, unreal, unreal engine, game engine, game engines, gameplay",
        "Physics": (
            "optics, photonics, aerodynamics, thermodynamics, satellite, spacecraft, quantum, "
            "electromagnetics"
        ),
        "UX design": "design, designer, figma, adobe, user research, wireframes, graphic design",
        "Marketing": "seo, social media, content creation, copywriting, communications",
        "Business roles": (
            "sales, human resources, recruitment, procurement, supply chain, business "
            "development, customer service, event planning"
        ),
        "Project management": "project coordination, pmp, project manager, project plans",
        "Published research": ("publications, neurips, icml, iclr, cvpr, peer reviewed, first author"),
    },
}
# Too common elsewhere: "networking events", "our construction clients", "a degree in physics".
_ONLY_IN_TITLE = frozenset(
    [
        "testing",
        "embedded",
        "silicon",
        "electrical",
        "electrical engineering",
        "hardware",
        "mechanical",
        "mechanical engineering",
        "manufacturing",
        "construction",
        "civil",
        "civil engineering",
        "infrastructure projects",
        "infrastructures",
        "networking",
        "cyber",
        "tax",
        "accounting",
        "audit",
        "finance",
        "physics",
        "satellite",
        "spacecraft",
        "quantum",
        "design",
        "designer",
        "marketing",
        "social media",
        "communications",
        "sales",
        "human resources",
        "recruitment",
        "procurement",
        "supply chain",
        "business development",
        "customer service",
        "project management",
        "project manager",
        "design patterns",
    ]
)
# Short names that are also normal words: "go above and beyond", "the rest", "excel at your work".
_EXACT = {
    word.casefold(): word
    for word in [
        "Go",
        "R",
        "C",
        "SAS",
        "SAP",
        "REST",
        "AI",
        "IA",
        "ML",
        "IT",
        "SoC",
        "RF",
        "BIM",
        "RTL",
        "ROS",
        "SRE",
        "QA",
        "MCP",
        "LoRA",
        "Apex",
        "Swift",
        "Rust",
        "Spring",
        "Rails",
        "Angular",
        "React",
        "Vue",
        "Helm",
        "Excel",
        "Cursor",
        "Unity",
        "Unreal",
        "Spark",
        "Tableau",
        "Snowflake",
        "Workday",
        "Ruby",
        "Scala",
        "Playwright",
        "Jest",
        "DAX",
        "Lambda",
        "SLAM",
        "CPA",
        "SEO",
        "Adobe",
        "Flask",
        "Unix",
    ]
}
# "R" and "C" alone are also initials and list letters, so they only count in a list of languages.
_IN_A_LIST = frozenset({"r", "c", "go"})

_TOKEN = re.compile(
    r"(?P<link>(?:https?://|www\.)\S+|\S+@\S+)|(?P<mark>[,()&:;.!?\u2022\n/|])|(?<!\w)\.net\b"
    r"|asp\.net\b|[^\W_]+\.js\b|[^\W_]+(?:\+\+|#)?",
    re.IGNORECASE,
)
_BETWEEN_LANGUAGES = frozenset(",/()&:")


@dataclass(frozen=True, slots=True)
class _Word:
    text: str
    start: int
    end: int
    before: str
    """The mark in front of it, if there is one."""


def _words(text: str) -> list[_Word]:
    words = []
    before = ""
    for match in _TOKEN.finditer(text):
        if match["mark"]:
            before = match[0]
        elif match["link"]:
            before = "\n"
        else:
            words.append(_Word(match[0].casefold(), match.start(), match.end(), before))
            before = ""
    return words


@dataclass(frozen=True, slots=True)
class _Phrase:
    name: str
    kind: Kind
    only_in_title: bool
    spelling: str | None


@cache
def _phrases() -> dict[str, dict[tuple[str, ...], _Phrase]]:
    """By first word, so that most words of a posting cost one look."""
    index: dict[str, dict[tuple[str, ...], _Phrase]] = {}
    for kind, names in _NAMES.items():
        for name, others in names.items():
            for phrase in (name.casefold(), *filter(None, others.split(", "))):
                key = tuple(word.text for word in _words(phrase))
                known = _Phrase(name, kind, phrase in _ONLY_IN_TITLE, _EXACT.get(phrase))
                index.setdefault(key[0], {})[key] = known
    return index


def find_skills(posting: Posting) -> tuple[Skill, ...]:
    """Each skill once, in the order in which the posting names them. The title comes first."""
    found: dict[str, Skill] = {}
    for in_title, text in ((True, posting.title), (False, posting.text)):
        for phrase, words in _named(text, in_title=in_title):
            found.setdefault(phrase.name, Skill(phrase.name, phrase.kind, in_title, words))
    return tuple(found.values())


def _named(text: str, *, in_title: bool) -> Iterator[tuple[_Phrase, str]]:
    index = _phrases()
    words = _words(text)
    at = 0
    while at < len(words):
        step = 1
        choices = index.get(words[at].text, {})
        # The longest phrase wins, so "data pipelines" is not also "data".
        for size in sorted({len(key) for key in choices}, reverse=True):
            part = words[at : at + size]
            phrase = choices.get(tuple(word.text for word in part))
            # "Train the model, serving ..." is not "model serving". "CI/CD" is one name.
            if not phrase or any(word.before not in ("", "/") for word in part[1:]):
                continue
            original = text[part[0].start : part[-1].end]
            if phrase.only_in_title and not in_title:
                continue
            if phrase.spelling and original != phrase.spelling:
                continue
            if original.casefold() in _IN_A_LIST and not _is_in_a_list(words, at):
                continue
            yield phrase, original
            step = size
            break
        at += step


def _is_in_a_list(words: list[_Word], at: int) -> bool:
    after = words[at + 1].before if at + 1 < len(words) else ""
    return words[at].before in _BETWEEN_LANGUAGES or after in _BETWEEN_LANGUAGES
