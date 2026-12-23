"""Build the research addendum from the unmasked score and native experiment ledger.

From this directory run python -m pip install reportlab==4.4.9, then python build.py.
The default output is restoration-study.pdf. There is no network access during build.
"""
import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


HERE = Path(__file__).resolve().parent
REPO = "https://github.com/SufianTA/PowerAgentBench/"
CHAPTER = "8d6a3a2bf97b38c65cb598720196b878dd189071"
FIRST_PASS = "8b894f63bb6239233521f7cd06d2ecc5c45dd1bc"
FREEZE = "79cd9ea64abeb40ef0389244552031b496bffc70"
W, H = letter
M = 52
BODY = W - 2 * M
INK = "#19302E"
TEXT = "#273C39"
MUTED = "#4A635F"
TEAL = "#007064"
PAPER = "#FAFBF8"
PALE = "#E3F1EB"
LINE = "#B2C6BE"


def tint(value):
    return colors.HexColor(value)


class Sheet:
    def __init__(self, out):
        self.c = Canvas(str(out), pagesize=letter, invariant=1, pageCompression=1)
        self.c.setTitle("When can a failed AC power-flow export be localized?")
        self.c.setAuthor("PowerGrid Engineering Lab")
        self.c.setSubject("Prospective field-restoration study and native AC solver transfer")

    def label(self, x, y, text, size=10, font="Helvetica", color=TEXT):
        self.c.setFillColor(tint(color))
        self.c.setFont(font, size)
        self.c.drawString(x, H-y, text)

    def rule(self, x, y, width=BODY, color=LINE):
        self.c.setStrokeColor(tint(color))
        self.c.setLineWidth(.55)
        self.c.line(x, H-y, x+width, H-y)

    def block(self, x, top, width, height, color):
        self.c.setFillColor(tint(color))
        self.c.rect(x, H-top-height, width, height, stroke=0, fill=1)

    def para(self, x, top, width, text, size=11, leading=15.8, color=TEXT):
        style = ParagraphStyle("p", fontName="Helvetica",
                               fontSize=size, leading=leading, textColor=tint(color), alignment=TA_LEFT)
        para = Paragraph(escape(text), style)
        _, height = para.wrap(width, H)
        para.drawOn(self.c, x, H-top-height)
        return top+height

    def page(self, number, section):
        self.block(0, 0, W, H, PAPER)
        self.label(M, 43, "POWERGRID   /   RESEARCH ADDENDUM", 9, "Helvetica-Bold", TEAL)
        self.label(410, 43, "23 DECEMBER 2026", 9, "Helvetica", MUTED)
        self.rule(M, 55)
        self.rule(M, 748)
        self.label(M, 768, section, 9, "Helvetica", MUTED)
        self.label(W-M-25, 768, f"{number} / 3", 9, "Helvetica-Bold", TEAL)

    def heading(self, top, text):
        self.label(M, top, text, 27, "Times-Bold", INK)

    def sub(self, y, text):
        self.label(M, y, text, 14, "Helvetica-Bold", INK)

    def links(self, y, items):
        x = M
        for title, url in items:
            width = self.c.stringWidth(title, "Helvetica-Bold", 9)
            self.label(x, y, title, 9, "Helvetica-Bold", TEAL)
            self.c.linkURL(url, (x,H-y-3,x+width,H-y+9), relative=0)
            self.rule(x, y+3, width, TEAL)
            x += width + 18

    def table(self, top, positions, headings, rows, row_height=29):
        self.block(M, top, BODY, 25, PALE)
        for x, label in zip(positions, headings):
            self.label(x, top+16, label, 8.8, "Helvetica-Bold", MUTED)
        y = top + 25
        for row in rows:
            for idx, (x, value) in enumerate(zip(positions, row)):
                self.label(x, y+row_height*.62, str(value), 10.2,
                           "Helvetica-Bold" if idx == len(row)-1 else "Helvetica",
                           TEAL if idx == len(row)-1 else TEXT)
            y += row_height
            self.rule(M, y)
        return y


def panel_one(s, score):
    s.page(1, "Field localization  /  Primary study")
    s.heading(100, "When can a failed AC power-flow")
    s.heading(133, "export be localized?")
    s.para(M,152,BODY,"PowerGrid adapter reviewer v1.1.0. A prospective study of reference-based repairs and native solver behavior under reactive limits.",14,19, MUTED)
    s.rule(M,206)
    s.sub(232,"A residual identifies a violated equation")
    s.para(M,244,BODY,"A stale voltage at one bus can appear as a generation or branch-flow error elsewhere. Starting with an export that fails the source equations, we replace individual reported values with values from a second, accepted state and rerun the same checks. The original verdict is retained.")
    s.sub(335,"Exact field recovery on matched references")
    s.para(M,347,BODY,"Exact recovery requires the original bus ID and quantity or the branch row, terminal and quantity for every planted edit. A partial or overbroad set receives zero credit.",10.8,15)
    b = score["primary"]["by_stratum"]
    a,j = b["single"], b["joint"]
    def ratio(row, field):
        return f"{row[field]}/{row['n']}"
    s.table(400,[M+8,250,353,471],["Planted changes","Max. residual","All differences","Restoration"],
            [["One scalar", ratio(a,"witness_exact_set"),ratio(a,"naive_exact_set"),ratio(a,"product_exact_set")],
             ["Two or three scalars",ratio(j,"witness_exact_set"),ratio(j,"naive_exact_set"),ratio(j,"product_exact_set")]],33)
    s.para(M,507,BODY,"The maximum residual located the right site in 16/18 single-field cases. Its reported quantity was comparable to the planted quantity in 12/18. All-differences lists every materially different field after ID alignment. With an exact pre-error reference, this simple baseline recovered both triples. The bounded restoration search stopped at pairs.")
    s.sub(605,"What the primary panel covered")
    s.para(M,618,BODY,"Four designed 3- to 6-bus topologies included radial, meshed and islanded circuits. Across 43 basic-profile observations, all 43 source decisions matched the curator's key. Six healthy, six unavailable-reference and three indeterminate cases produced zero repair claims. Two additional histories shared one observable input.")
    s.links(722,[("Trial design and complete score",REPO+"tree/"+CHAPTER+"/gridwork-acpf/research/diagnostic_extension/challenge"),
                 ("First-pass predictions",REPO+"tree/"+FIRST_PASS+"/gridwork-acpf/research/lab_program/localization")])
    s.c.showPage()


def panel_two(s, score):
    s.page(2, "Field localization  /  Alternate-root controls")
    s.heading(103, "What if the reference is a different root?")
    s.para(M,124,BODY,"An identical circuit can admit multiple voltage solutions. On a separable three-bus fork, we kept one branch fixed and alternated the other branch's high- and low-voltage roots. The accepted references differed from the intended pre-error state in four legitimate scalar fields.",12,17,MUTED)
    s.sub(226,"Fresh panel using the same frozen algorithm")
    s.para(M,239,BODY,"The 14 observations were sealed separately. For fields shared by both roots the reference still contains the intended replacement value. In the missing-value group, the reference supplies a different physically admissible value.",10.8,15)
    b = score["cross_root"]["by_stratum"]
    def exact(stratum, field):
        return f"{b[stratum][field]}/{b[stratum]['n']}"
    s.table(306,[M+8,252,355,471],["Planted changes","Max. residual","All differences","Restoration"],
            [["Shared value, one field",exact("common_single","witness_exact_set"),exact("common_single","naive_exact_set"),exact("common_single","product_exact_set")],
             ["Shared values, two fields",exact("common_joint","witness_exact_set"),exact("common_joint","naive_exact_set"),exact("common_joint","product_exact_set")],
             ["Missing intended value",exact("missing_value_single","witness_exact_set"),exact("missing_value_single","naive_exact_set"),exact("missing_value_single","product_exact_set")]],29)
    s.para(M,434,BODY,"The reviewer withheld a repair in all four missing-value cases. Two healthy cross-root observations also produced no repair. The low root's voltage of about 0.236 pu is below the input's 0.5 pu operating minimum. This panel tests basic power-flow equations. Stability and operating suitability require separate evidence.")
    s.sub(538,"How to interpret a returned repair")
    s.para(M,551,BODY,"The curator compared all 34 proposed repairs across both panels to independently checked clean roots. Identical inputs with two generating histories received the same sufficient substitution. It matched only one history. A repair identifies an exported channel to inspect. The responsible implementation stage remains undetermined.")
    s.para(M,633,BODY,"The method checks source identity, profile and reference admission before trying repairs. It compares aligned magnitudes, wrapped angles, generation by bus and oriented terminal P/Q. At its default 12-field cap it can run 78 extra full checks. Larger discrepancy sets produce a budget abstention.",10.5,14.5)
    s.links(722,[("Frozen implementation",REPO+"commit/"+FREEZE),
                 ("Root construction and score",REPO+"tree/"+CHAPTER+"/gridwork-acpf/research/diagnostic_extension/challenge")])
    s.c.showPage()


def panel_three(s, ledger, polish, intervention):
    s.page(3, "Native solver transfer  /  Engineering interpretation")
    s.heading(103,"Does reference switching explain the gap?")
    s.para(M,124,BODY,"Native MATPOWER 8.1 and PowerGrid ran on French RTE and PEGASE models, then on a separately preregistered Polish network. Each engine solved three loads under basic, original reactive limits and widened original-reference limits. All active and reactive demands were scaled together.",12,17,MUTED)
    s.sub(219,"Maximum differences under original reactive limits")
    s.para(M,232,BODY,"Voltage is a magnitude difference. Terminal is the largest P or Q component difference on the source MVA base. Materiality requires exceeding either cutoff, 0.0001 pu for voltage or 0.001 pu for terminal power.",10.8,15)
    keyed = {(x["metadata"]["case"],x["metadata"]["load_percent"]):x for x in ledger["strata"]}
    selected = [("RTE",keyed["case2848rte",p]) for p in (98,102)]
    selected.extend([("PEGASE",keyed["case89pegase",102]),("Poland",polish)])
    rows=[]
    for network, stratum in selected:
        original=next(p for p in stratum["pairs"] if p["treatment"]=="original_qlim")
        wide=next(p for p in stratum["pairs"] if p["treatment"]=="widened_qlim")
        if any(p["statuses"] != ["converged","converged"] for p in (original,wide)):
            raise ValueError("Native table requires two converged engines in both treatments")
        rows.append([f"{network}, {stratum['metadata']['load_percent']}%",f"{original['max_vm_pu']:.3g}",
                     f"{original['max_terminal_component_pu']:.3g}", "Below both" if not wide["material"] else "Exceeded cutoff"])
    s.table(290,[M+8,168,289,426],["Network, load","Voltage (pu)","Terminal (pu)","After widening"],rows,26)
    s.para(M,434,BODY,"On RTE (2,848 buses), terminal powers crossed the cutoff at both perturbed loads while voltage stayed below it. MATPOWER switched its reference from bus 1759 to 19 to 2578. Widening only the initial reference generator's reactive range to ±10 million MVAr removed the switches and restored bus 19 to 12 MW.")
    s.sub(530,"Poland kept its reference. A local intervention moved the peak.")
    original, local, joint = intervention["conditions"]
    assert intervention["case"]=="case2746wop" and intervention["load_percent"]==102
    s.para(M,544,BODY,"At +2% load the 2,746-bus Polish model retained reference bus 28. In an exploratory follow-up, raising only generator 199's Q maximum at bus 896 reduced the receiving-end Q gap on branch 2983 "
           f"from {original['row2983_q_gap_mvar']:.2f} to {local['row2983_q_gap_mvar']:.6f} MVAr. The largest terminal gap moved to branch "
           f"{local['pair']['branch_row']} and still exceeded the cutoff ({local['pair']['max_terminal_component_pu']:.4f} pu).")
    s.para(M,623,BODY,"Widening Q ranges at five selected PV buses together reduced the maximum voltage and terminal gaps to "
           f"{joint['pair']['max_vm_pu']:.2g} and {joint['pair']['max_terminal_component_pu']:.2g} pu. Minimality is unknown. "
           "All French and Polish source audits remained indeterminate. The designed panels used repeated circuits and separate AI roles. These experiments do not measure human debugging time.",10.5,14.5)
    s.links(722,[("Native ledgers",REPO+"tree/0cbe19951c96f1f07cda2788ab73220695ef5c84/gridwork-acpf/research/diagnostic_extension/transfer"),
                 ("Polish intervention run",REPO+"actions/runs/51411049988"),
                 ("Reviewer release",REPO+"releases/tag/powergrid-adapter-review-v1.1.0")])
    s.c.showPage()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score",type=Path,default=HERE.parent/"challenge/score.json")
    parser.add_argument("--ledger",type=Path,default=HERE.parent/"transfer/ledger.json")
    parser.add_argument("--polish",type=Path,default=HERE.parent/"transfer/polish-ledger.json")
    parser.add_argument("--intervention",type=Path,default=HERE.parent/"transfer/polish-intervention.json")
    parser.add_argument("--output",type=Path,default=HERE/"restoration-study.pdf")
    args=parser.parse_args()
    score=json.loads(args.score.read_bytes())
    ledger=json.loads(args.ledger.read_bytes())
    s=Sheet(args.output)
    panel_one(s,score)
    panel_two(s,score)
    polish=json.loads(args.polish.read_bytes())
    intervention=json.loads(args.intervention.read_bytes())
    panel_three(s,ledger,next(x for x in polish["strata"] if x["metadata"]["load_percent"]==102),intervention)
    s.c.save()


if __name__=="__main__":
    main()
