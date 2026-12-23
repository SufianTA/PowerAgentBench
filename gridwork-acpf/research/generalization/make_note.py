"""Build the standalone study brief with ReportLab 4.4.10 (standard PDF fonts)."""
import argparse
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph,Table,TableStyle
from xml.sax.saxutils import escape

INK=colors.HexColor("#152B36")
ACC=colors.HexColor("#096966")
GRAY=colors.HexColor("#52656C")
LIGHT=colors.HexColor("#D9E3E3")
W,H=letter
REPO="https://github.com/SufianTA/PowerAgentBench"
TAG="powergrid-conversion-generalization-v1.1.0"
ROOT=f"{REPO}/tree/{TAG}/gridwork-acpf/research/generalization"


class Note:
    def __init__(self,path):
        self.c=Canvas(str(path),pagesize=letter,invariant=1,pageCompression=1)
        self.c.setTitle("When an offline generator changes an AC power-flow solution")
        self.c.setAuthor("PowerGrid research project")
        self.page=0

    def new(self,section):
        if self.page:
            self.end()
        self.page+=1;self.y=H-65
        c=self.c;c.setFillColor(ACC);c.setFont("Helvetica-Bold",9)
        c.drawString(48,H-34,"POWERGRID  /  RESEARCH NOTE")
        c.setFillColor(GRAY);c.setFont("Helvetica",9);c.drawRightString(W-48,H-34,section)
        c.setStrokeColor(LIGHT);c.line(48,H-43,W-48,H-43)

    def end(self):
        if self.y<48:
            raise ValueError(f"Overfull page {self.page}: {self.y}")
        c=self.c;c.setStrokeColor(LIGHT);c.line(48,39,W-48,39)
        c.setFont("Helvetica",8);c.setFillColor(GRAY);c.drawString(48,25,"Technical report  |  23 December 2026")
        c.drawRightString(W-48,25,f"{self.page} / 4");c.showPage()

    def para(self,text,size=10.3,font="Helvetica",space=7,leading=None,color=INK):
        style=ParagraphStyle("text",fontName=font,fontSize=size,leading=leading or size*1.33,textColor=color,
                             alignment=TA_LEFT,allowWidows=0,allowOrphans=0)
        item=Paragraph(text,style);_,h=item.wrap(W-96,700)
        self.y-=h;item.drawOn(self.c,48,self.y);self.y-=space

    def h(self,text):
        self.para(text,13,"Helvetica-Bold",5,color=ACC)

    def title(self,text):
        self.para(text,23,"Times-Bold",10,26)

    def table(self,cols,data,widths):
        def cell(v,h=False):
            return Paragraph(escape(v),ParagraphStyle("cell",fontName="Helvetica-Bold" if h else "Helvetica",
                        fontSize=9,leading=11.5,textColor=colors.white if h else INK))
        tb=Table([[cell(c,True) for c in cols]]+[[cell(v) for v in row] for row in data],colWidths=widths)
        tb.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),("BACKGROUND",(0,0),(-1,0),ACC),
                                ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F2F6F5")]),
                                ("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7),
                                ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]))
        _,h=tb.wrap(W-96,700);self.y-=h;tb.drawOn(self.c,48,self.y);self.y-=9

    def link(self,label,url):
        self.para(f'<link href="{escape(url)}" color="#096966"><u>{escape(label)}</u></link>',9.1,space=3)


def make(path):
    n=Note(path);n.new("Native converter semantics")
    n.title("When an offline generator changes an AC power-flow solution")
    n.para("<b>Question.</b> If a source file lists an offline unit before an online generator at the same regulated bus, does converting the file preserve voltage control? We compared two pinned pandapower revisions with native MATPOWER 8.1 on identical inputs. The unmodified importer could assign the voltage-controlling role to the offline unit. A small change that selects an available representative restored agreement on the tested cases.")
    n.h("Isolation on the French 1,888-bus case")
    n.para("A transformer correction brought reported branch flows into agreement with the branch equations at the converter's own voltages. Its solved state still differed from MATPOWER by 4.69146 MVAr. In 17 paired interventions, moving the online generator first at buses 817 and 973 left MATPOWER unchanged and reduced the largest terminal difference below one billionth of a MVAr. Changing bus 817 alone left 0.71813 MVAr. Changing bus 973 alone left the original peak. Negative controls retained the baseline.")
    n.para("The candidate patch leaves the source rows in place, preserves unit service flags and obtains the target voltage from the selected representative. It retains the first active source row as the tie-breaker. A three-bus example reproduces the error without an ambiguous network. At a reference bus the same ordering can prevent the native converter from finding any active reference.")
    n.h("Original inputs, same native MATPOWER reference")
    n.table(["Source","Ordinary upstream","With role patch"],[
        ("Three-bus PV, offline unit first","32.93219 MVAr","1.99e-13"),
        ("Three-bus reference, offline unit first","No reference available","1.99e-13"),
        ("French 1,888","4.69146 MVAr","9.14e-10"),
        ("PGLib SDET-588","133.13048 MVAr","6.48e-10"),
        ("PGLib GOC-793","228.38681 MVAr","1.81e-10"),
        ("PGLib SNEM-197 control","7.53e-12","7.53e-12")],[239,153,124])
    n.para("Maximum absolute component difference across active and reactive powers at both ends of every source branch, in MW or MVAr as applicable. The development comparator was pinned at 9860f086. The French and three PGLib inputs were diagnostic follow-ups selected after previous results. Tests on the November transformer-fix merge are reported separately.",9.2,color=GRAY)
    n.link("Original-source case receipts, patch and native regression",ROOT+"/roles")
    n.new("Prospective external replication")
    n.title("An electrically inert change makes a testable prediction")
    n.para("Before inspecting the larger files, we registered a rule for the typical-operations PGLib-OPF sources containing 2,001 to 4,500 buses. Of 17 candidates, the smallest case in each of five named families was selected. On each successful MATPOWER baseline we chose the lowest-numbered eligible PV bus. We inserted an exact copy of its first generator, changed only the copy's service status to offline, and kept the original unit, its target, and the network unchanged.")
    n.para("For this fixed-dispatch AC flow, adding an unavailable unit should leave every voltage and terminal power unchanged. The registered endpoint required both maximum voltage-magnitude change and maximum terminal-component change to be at most 1e-6 pu. Selection did not depend on the size or direction of a converter discrepancy.")
    n.h("Maximum terminal change after inserting the offline record")
    n.table(["Selected network","Test bus","MATPOWER","Upstream","Patched"],[
        ("GOC, 2,312 buses","24","0","0.015936 pu","3.24e-12 pu"),
        ("Poland, 2,383 buses","10","0","0.14946 pu","0"),
        ("RTE, 2,848 buses","--","Reference error","Unobserved","Unobserved"),
        ("SDET, 2,853 buses","--","No convergence","Unobserved","Unobserved"),
        ("PEGASE, 2,869 buses","32","0","1.01997 pu","0")],[156,55,106,103,96])
    n.para("Three of five selected networks yielded measured pairs. All three showed the predicted failure in the unmodified converter. The patch restored invariance in all three. The largest voltage-magnitude changes before the patch were 0.000703, 0.009857 and 0.018599 pu respectively. Across all six patched representations the largest terminal difference from the independent MATPOWER solution was 5.97e-12 pu.")
    n.h("What the sample supports")
    n.para("These are reproducible counterexamples to row-order invariance and evidence for a narrowly scoped repair. They do not estimate prevalence on utility systems. Named families can share source lineage. Two registered sources did not produce a reference under the prescribed setup. An earlier 26-file panel likewise yielded only 15 paired assessments. Both panels retain failures and count each source once.")
    n.para("Terminal agreement also does not settle how to interpret a regulated bus without online generation. The unmodified French source has four regulated buses without online generators. The conservative full-source reviewer still abstains there, even when the corrected numerical states agree.",9.6)
    n.link("Prospective selection rule, frozen case roster, results and missing observations",ROOT+"/external/permutation")
    n.new("Prior art, falsification and reproducibility")
    n.title("What survived the stronger baselines")
    n.h("The original transformer result has an upstream explanation")
    n.para("Pandapower fixed low-to-high transformer tap and phase treatment, and capacitive charging, before the contributor release. Across the same twenty constructed cases the upstream fix and our metered adapter each passed all twenty. On IEEE 300 both reached numerical precision. The defensible contribution for those cases is reproducibility on the archived 3.5.6 release. This study found no accuracy advantage for the earlier adapter over corrected upstream on that panel.")
    n.h("A separate error in the comparator")
    n.para("The tested native comparator took both generator active-power arrays from the reference result. Adding 1 MW to the observed generator reading still passed. A clean control passed as expected; independent generator-Q and branch-P changes failed. A one-line correction on the pinned development revision caused the altered generator-P case to fail and preserved the other three outcomes. This controlled result concerns validation of a reported reading, not the native calculation of generator output.")
    n.h("A pre-solve test and its counterexamples")
    n.para("Two graph-colored voltage probes recover the four coefficients of a fixed, local, two-terminal linear current model, given known branch identity. On a constructed pair of parallel circuits, exchanging series impedances preserved the nodal matrix and all flat-voltage currents. The two-probe test found both wrong rows. On six real network compilations, a single flat probe detected exactly the same rows; direct native matrix access matched the recovered coefficients within 2.73e-12 pu. A nonlinear evaluator can pass all three requested inputs and disagree elsewhere. The finite-precision reviewer abstains when the stated measurement error permits either conclusion.")
    n.h("Availability and scope")
    n.para("The study uses synthetic circuits and public benchmark networks, fixed topology, the balanced pi branch model and basic Newton AC power flow with reactive-limit switching disabled. Results do not qualify OPF, operational deployment or conflicting targets among simultaneously available generators. The candidate patches and regression programs are published on the contributor fork. Maintainer review and independent adoption are separate outcomes.")
    n.link("Source, protocols, machine-readable ledgers and reproducible test suites",ROOT)
    n.link("Pandapower upstream transformer correction and preceding issue", "https://github.com/e2nIEE/pandapower/pull/3330")
    n.link("PGLib-OPF v23.07 benchmark sources","https://github.com/power-grid-lib/pglib-opf/tree/dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3")
    n.link("MATPOWER 8.1 reference implementation","https://github.com/MATPOWER/matpower/tree/1a828c7af590714499284e36ee9c81273388c594")
    n.link("PowerModels and PowSyBl prior work, native validation comparison and source history",ROOT+"/related/RELATED_WORK.md")
    n.new("Scope of the generator finding")
    n.title("One physical test, two conversion paths")
    n.h("What was already documented")
    n.para("Pandapower issue 2685 documented co-located generator classification. In October and November 2026, contributors demonstrated that the first machine receives voltage control and later machines become static generators. They discussed the loss of additional voltage targets using available units. Our experiment tests the narrower case of an unavailable first unit. It measures effects on the solved network and preserves the existing one-regulator convention when applying the correction.")
    n.link("Issue 2685 and the upstream modeling discussion", "https://github.com/e2nIEE/pandapower/issues/2685")
    n.h("An independent answer from a two-bus circuit")
    n.para("A lossless reactance joining a fixed slack voltage to a generator with fixed voltage and active power admits a closed-form high-voltage solution. Using the online target gives 1.040000 pu and a 5.517734-degree angle. If the generator is instead treated as a fixed injection with zero reactive power, the alternate equations predict 0.994936 pu and 5.768480 degrees. The unmodified offline-first case follows that second solution. Both patched orderings follow the physical PV solution. The released test checks the oriented active and reactive powers at both terminals as well as the voltages.")
    n.link("Closed-form equations and native comparison", ROOT+"/analytic")
    n.h("Does the same error transfer to the PowerIO route?")
    n.para("PowerArena's archived setup uses PowerIO 0.12.5 to emit a native pandapower model. In a separate offline trial using that public converter and pandapower 3.5.6, four literal MATPOWER files changed the ordering at a PV bus or at the reference. In this route, swapping the rows left voltages and terminal powers unchanged in both pairs. Across the four inputs, terminal differences from native MATPOWER were at most 1.95e-15 pu. The direct importer finding is specific to its path. These runs establish an independent negative control.")
    n.link("Literal inputs, package versions and platform-path measurements", ROOT+"/arena_path")
    n.h("Direct observation on hosted PowerArena")
    n.para("We also submitted the two PV orderings as guest custom cases to the hosted basic profile. MATPOWER and pandapower each returned identical voltage magnitudes, angles and oriented terminal powers under the swap. Across the engines, the largest terminal difference was 2.27e-13 MVAr. All four solver outputs were marked verified. The guest quota prevented a hosted reference-bus comparison in this release. The full reference-bus pair was observed in the independent offline trial above.")
    n.link("Sanitized hosted outputs and independent verifier", ROOT+"/arena_hosted")
    n.h("A benchmark consequence that can be checked")
    n.para("At 1e-4 pu, two of three assessable larger original cases matched MATPOWER on both measured quantities with the unmodified importer. After inserting a disabled row, zero of three matched. The patched importer matched all three under both representations. Two of five selected references were unavailable throughout. The counts stayed the same across five proposed tolerances from 1e-6 through 1e-2 pu. This post hoc check covers voltage magnitudes and terminal powers. Official platform scoring uses additional quantities and references.")
    n.link("Sensitivity table and independent reproduction", ROOT+"/REPRODUCE.md")
    n.end();n.c.save()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("output",type=Path)
    make(p.parse_args().output)
