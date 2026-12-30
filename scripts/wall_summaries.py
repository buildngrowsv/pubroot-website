"""Explain what sources flag without treating a journal action as proof of intent."""

import json
from pathlib import Path

RESEARCH = Path(__file__).resolve().parents[1] / "research"

# These describe the scope of a classification. Use individual notice evidence
# when available. Never invent a perpetrator, method, motive or specific panel.
DESCRIPTIONS = {
    "compromised peer review": (
        "The paper passed a compromised peer-review process",
        "Retraction Watch reports that peer review fell outside the journal’s independent standards or verification rules."),
    "subverted editorial oversight": (
        "An editor subverted the journal’s review process or used false credentials",
        "Retraction Watch flags handling by a journal or guest editor who bypassed editorial standards or concealed conflicts."),
    "stolen peer-review material": (
        "Material shared confidentially during peer review may have been taken",
        "Retraction Watch identifies a manuscript accessed during peer review as the reported source of material in the article."),
    "data fabrication or falsification": (
        "Study data may have been invented or altered",
        "The allegation is that the reported numbers do not reflect what researchers actually measured."),
    "image fabrication or falsification": (
        "An image may have been created or altered to show a false result",
        "The concern is that a figure presents something the experiment did not show."),
    "fabrication or falsification of results": (
        "The paper may report results the study never produced",
        "The allegation concerns invented outcomes or changes to what the experiment actually found."),
    "data manipulation": (
        "The study’s measurements may have been altered",
        "The concern is that changes to the underlying data distorted what the measurements showed."),
    "image manipulation": (
        "An image may have been edited in a misleading way",
        "The concern is that the published figure may show different evidence from the original image."),
    "manipulation of results": (
        "The reported outcome may have been manipulated",
        "The concern is that the reported outcome differs from what the analysis showed."),
    "data plagiarism": (
        "The study may have presented someone else’s data as its own",
        "Retraction Watch flags possible reuse of measurements or other data without proper credit."),
    "image plagiarism": (
        "The paper may have used someone else’s images without credit",
        "Retraction Watch flags possible copying of images presented as evidence for this study."),
    "text plagiarism": (
        "The paper may have copied passages without credit",
        "Retraction Watch flags wording that may have been taken from another source without proper attribution."),
    "plagiarism in the article": (
        "The paper may have passed off earlier work as original",
        "Retraction Watch flags possible plagiarism. Its classification does not identify which parts of the article overlap."),
    "false or forged authorship": (
        "The paper may list someone falsely as an author",
        "Retraction Watch questions whether a name on the byline legitimately belongs there."),
    "a false or forged affiliation": (
        "The paper may claim a false link to an institution",
        "The concern is that a listed affiliation misrepresents where an author worked or conducted research."),
    "paper mill involvement": (
        "A paper mill may have supplied the manuscript",
        "Retraction Watch flags a possible link to a business that produces papers for others to publish under their names."),
}

# Apply group context only when a record has the corresponding notice or
# published report. Never assign every indicator in a batch to a single paper.
BATCH_NOTICES = {
    "10.1177/10641246251331509": (
        "Sage’s joint notice describes warning signs across the group, including irrelevant citations and possible coordination between authors and reviewers."),
    "10.3233/jifs-219434": (
        "The joint notice flags unusual citations and identities of authors or reviewers that the publisher could not verify across the group."),
}
BATCH_REPORTS = {
    "https://retractionwatch.com/2022/09/28/exclusive-hindawi-and-wiley-to-retract-over-500-papers-linked-to-peer-review-rings/":
        "Hindawi found repeated wording in reviews and unusually quick reviews across its journals. It suspected that editors and reviewers worked together to push papers through.",
    "https://retractionwatch.com/2023/04/05/wiley-and-hindawi-to-retract-1200-more-papers-for-compromised-peer-review/":
        "Wiley reported that paper mills targeted special issues at Hindawi. Across those issues it found signs of fake identities and fabricated content.",
    "https://retractionwatch.com/2023/12/19/hindawi-reveals-process-for-retracting-more-than-8000-paper-mill-articles/":
        "Hindawi screened special issues for signs such as irrelevant citations and data that did not match the research described. It withheld some details about individual papers.",
    "https://retractionwatch.com/2022/09/09/physics-publisher-retracting-nearly-500-likely-paper-mill-papers/":
        "IOP investigated whether a business had produced, changed or sold conference papers. Its statement concerns the group as a whole.",
    "https://retractionwatch.com/2022/07/26/crystallography-database-flags-nearly-1000-structures-linked-to-a-paper-mill/":
        "The wider investigation linked published crystal structures to a suspected paper mill. A crystallography database flagged hundreds of entries for review.",
    "https://retractionwatch.com/2025/07/29/frontiers-retract-122-articles-links-thousands-other-publishers-journals-to-unethical-network/":
        "Frontiers uncovered a network of roughly 35 authors, editors and reviewers trading undisclosed peer reviews and citations across five of its journals, and linked more than 4,000 articles at seven other publishers to the group.",
    "https://retractionwatch.com/2026/08/12/biology-journal-pulls-100-articles-and-counting-from-special-issues-for-peer-review-manipulation/":
        "Elsevier retracted more than 120 articles from guest-edited special issues of the journal after identifying systematic, coordinated manipulation of peer review alongside authorship and image concerns across the batch.",
    "https://retractionwatch.com/2026/09/22/elsevier-journal-retracts-100-papers-for-authorship-issues-editor-conflicts-of-interest/":
        "Following Web of Science delisting, Science of the Total Environment retracted over 160 articles, citing associate editors who handled papers by recent or active coauthors as well as unapproved authorship changes across the group.",
    "https://retractionwatch.com/2026/11/02/computing-journal-retracts-13-papers-including-four-from-past-eic/":
        "Elsevier retracted 13 articles—including four coauthored by a former co-editor-in-chief—citing unauthorized authorship changes and irrelevant citations to authors and peer reviewers across the group.",
    "https://retractionwatch.com/2026/04/14/bmj-group-journal-medical-genetics-retracts-special-issue-compromised-peer-review/":
        "BMJ Group retracted seven of eight papers from a special issue after finding that an unnamed guest editor clustered reviewers at one institution and forensic tools flagged improbable shared device use across multiple submissions.",
    "https://retractionwatch.com/2026/07/08/exclusive-sage-to-retract-multiple-articles-by-dismissed-rising-star-for-compromised-peer-review-process/":
        "Sage retracted eight articles coauthored by the journal’s former editor-in-chief after an audit found a compromised peer-review process for his submissions.",
    "https://retractionwatch.com/2026/07/14/sage-retracts-eight-papers-by-former-radboud-rising-star-for-compromised-peer-review-process/":
        "Sage retracted eight articles coauthored by the journal’s former editor-in-chief after an audit found a compromised peer-review process for his submissions.",
    "https://retractionwatch.com/2026/01/08/finance-professor-brian-lucey-ireland-elsevier-journals-retractions/":
        "Elsevier retracted a dozen articles coauthored by a finance professor across three journals he edited, stating that he oversaw review and made the final acceptance decisions on his own submissions.",
    "https://retractionwatch.com/2026/01/29/journal-testing-evaluation-astm-batch-retracted-articles-compromised-peer-review/":
        "ASTM International initiated 147 retractions across special sections after a vendor detected irregular peer-review patterns that compromised independent review.",
    "https://retractionwatch.com/2026/02/03/mega-journal-heliyon-retracts-hundreds-of-papers-after-internal-audit/":
        "After Clarivate placed Heliyon on hold, an internal publisher audit led to hundreds of retractions across the journal for citation stacking, unapproved authorship changes and compromised review or references.",
    "https://retractionwatch.com/2026/11/03/bioengineered-retracts-119-more-papers-as-investigation-continues/":
        "After suspending submissions and flagging over 1,000 papers for investigation, Taylor & Francis retracted 119 more Bioengineered articles amid ongoing audits of image reuse and suspected paper-mill backlogs.",
    "https://retractionwatch.com/2025/04/17/sage-journal-intelligent-fuzzy-systems-retracts-678-more-papers/":
        "Sage concluded a 1,561-paper cleanup at the acquired journal after investigators identified compromised peer review, citation manipulation and suspected paper-mill indicators across the batches.",
    "https://retractionwatch.com/2026/01/13/sage-journal-retracts-more-than-40-papers-peer-review-authorship-concerns/":
        "After the journal lost its impact factor over citation stacking, Sage retracted 45 papers citing patterns of citation manipulation, indicators of third-party involvement and compromised peer review across the batch.",
    "https://retractionwatch.com/2025/05/14/dozens-of-elsevier-papers-retracted-over-fake-companies-and-suspicious-authorship-changes/":
        "Across roughly 60 retracted Elsevier papers, solo submissions listed Caucasus-region companies that could not be confirmed in business registries and then added coauthors during peer review.",
}


def join(items):
    if len(items) < 3:
        return " and ".join(items)
    return ", ".join(items[:-1]) + ", and " + items[-1]


def describe(record, reasons):
    issues = record["issues"]
    headline, summary = DESCRIPTIONS[issues[0]]
    extra_issues = list(issues[1:])
    context = list(record.get("context", []))
    plagiarism = "plagiarism" in issues[0]
    if plagiarism and "Taken from Dissertation/Thesis" in reasons:
        headline = "The paper may have taken material from a thesis without credit"
        summary = "Retraction Watch identifies a thesis or dissertation as the reported source of the material."
    elif plagiarism and "Taken via Peer Review" in reasons:
        headline = "Material shared during peer review may have been taken without credit"
        summary = "The reported source was a manuscript that a reviewer had access to before publication."
        if "stolen peer-review material" in extra_issues:
            extra_issues.remove("stolen peer-review material")
    elif plagiarism and "Taken via Translation" in reasons:
        headline = "Earlier work may have been translated and presented as original"
        summary = "Retraction Watch flags reuse of another source through translation."
    elif issues[0] == "stolen peer-review material":
        plagiarism_extra = [item for item in extra_issues if "plagiarism" in item]
        if plagiarism_extra:
            headline = "Material shared during peer review may have been taken without credit"
            summary = "The reported source was a manuscript that a reviewer had access to before publication."
            for item in plagiarism_extra:
                extra_issues.remove(item)
    elif issues[0] == "compromised peer review":
        if "subverted editorial oversight" in extra_issues:
            headline = "An editor and compromised peer review steered the paper to acceptance"
            summary = "Retraction Watch flags both subverted editorial handling and a peer-review process that fell short of independent standards."
            extra_issues.remove("subverted editorial oversight")
        elif "paper mill involvement" in extra_issues:
            headline = "A suspected paper mill submission passed a compromised review"
            summary = ("Retraction Watch flags a compromised peer-review process alongside suspected involvement by a business "
                       "that supplies manuscripts for publication under others’ names.")
            extra_issues.remove("paper mill involvement")
        elif "computer-generated or AI-assisted content" in context:
            headline = "A paper with AI-generated or automated content passed a compromised review"
            summary = "Retraction Watch flags both a compromised peer-review process and computer-generated or AI-assisted text."
            context.remove("computer-generated or AI-assisted content")
    elif issues[0] == "subverted editorial oversight" and "undisclosed conflicts of interest" in context:
        headline = "A conflicted editor handled the paper outside editorial rules"
        summary = "Retraction Watch flags subverted editorial oversight and undisclosed conflicts of interest involving the handling editor."
        context.remove("undisclosed conflicts of interest")
    elif issues[0] == "paper mill involvement":
        if "Compromised Peer Review" in reasons:
            headline = "A suspected paper mill submission passed a compromised review"
            summary = ("Retraction Watch flags a possible link to a business that supplies papers to publish under others’ names. "
                       "It also reports that peer review fell short of the journal’s standards.")
            if "compromised peer review" in extra_issues:
                extra_issues.remove("compromised peer review")
        elif "Concerns/Issues about Peer Review" in reasons and "Concerns/Issues about Data" in reasons:
            concerns = ["data", "peer review"]
            if "questions about citations or attribution" in context:
                context.remove("questions about citations or attribution")
                concerns.insert(1, "citations")
            summary = ("Retraction Watch suspects a business produced the paper for others to publish under their names. "
                       f"It also questions the {join(concerns)}.")
        if "Informed/Patient Consent - None/Withdrawn" in reasons:
            context.append("missing or withdrawn patient consent")
        if "Lack of IRB/IACUC Approval and/or Compliance" in reasons:
            context.append("problems with ethics approval or compliance")
    elif issues[0] == "image manipulation" and "duplicated images" in context:
        headline = "Images may have been edited and used more than once"
        context.remove("duplicated images")
    elif issues[0] == "false or forged authorship" and "Lack of Approval from Author" in reasons:
        headline = "The author list may have been used without permission"
        summary = "Retraction Watch flags false authorship and missing approval from an author."
    if extra_issues:
        summary += " The record also flags " + join(extra_issues) + "."
    if context:
        summary += " The record also notes " + join(context) + "."
    if "Objections by Author(s)" in reasons:
        record["response"] = "Retraction Watch records an objection from at least one author."
    elif "Author Unresponsive" in reasons:
        record["response"] = "Retraction Watch reports that at least one author did not respond."
    group = BATCH_NOTICES.get(record["notice"]) or BATCH_REPORTS.get(record.get("report"))
    if group:
        record["groupNote"] = group
    record.update(headline=headline, explanation=summary, basis="record")


def add_details(groups):
    details = json.loads((RESEARCH / "wall-details.json").read_text(encoding="utf-8"))
    figures = json.loads((RESEARCH / "wall-figures.json").read_text(encoding="utf-8"))
    for items in groups.values():
        for item in items:
            key = item["doi"]
            if key in details:
                detail = details.pop(key)
                if detail["notice"] != item["notice"] or not detail["headline"] or not detail["explanation"]:
                    raise ValueError(f"Check updated journal notice for {key}")
                if "evidence" in detail and not detail["evidence"].startswith("https://"):
                    raise ValueError(f"Invalid evidence URL for {key}")
                item.update(detail, basis="case")
            elif item["notice"] in figures:
                match = figures[item["notice"]]
                if match["doi"] == key:
                    topic = match["topic"]
                    reference = "Figure " + match["figure"]
                    item["figure"] = (f"The journal notice discusses {topic} and cites {reference}." if topic
                                      else f"The journal notice cites {reference}.")
    if details:
        raise ValueError(f"Recheck case summaries without current notices: {sorted(details)}")
