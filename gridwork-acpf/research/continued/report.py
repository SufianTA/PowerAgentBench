"""Render the four-page contributor research note; requires ReportLab 4.4.10."""
import argparse
import importlib.util
import io
import json
import math
from pathlib import Path

from reportlab.graphics import renderPDF
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, Line, String
from reportlab.lib import colors

HERE = Path(__file__).resolve().parent
TAG = "powergrid-reactive-capability-v1.2.0"
BASE = "https://github.com/SufianTA/PowerAgentBench/tree/" + TAG + "/gridwork-acpf/research/continued"
BLUE = colors.HexColor("#086467")
RUST = colors.HexColor("#A44224")
GRAY = colors.HexColor("#626971")


def load_layout(path):
    spec = importlib.util.spec_from_file_location("prior_note_layout",path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Note


def figure(n,rows):
    d = Drawing(510,158)
    plot = LinePlot()
    plot.x,plot.y,plot.width,plot.height = 41,30,392,107
    plot.xValueAxis.valueMin,plot.xValueAxis.valueMax = -80,30
    plot.xValueAxis.valueSteps = [-80,-60,-40,-20,0,20,30]
    plot.yValueAxis.valueMin,plot.yValueAxis.valueMax = .9,1.18
    plot.yValueAxis.valueSteps = [.90,.95,1.,1.05,1.10,1.15]
    for axis in (plot.xValueAxis,plot.yValueAxis):
        axis.labels.fontName="Helvetica"
        axis.labels.fontSize=7
        axis.strokeColor=GRAY
    plot.yValueAxis.visibleGrid=1
    plot.yValueAxis.gridStrokeColor=colors.HexColor("#DFE5E5")
    q0=400*(1.04**2-math.sqrt(1.04**2-.1**2))
    series=[]
    palettes=[RUST,GRAY,BLUE]
    for i,(width,arm,order) in enumerate(((5,"stock","AB"),(40,"stock","BA"),(45,"equivalent","AB"))):
        points=[]
        for qd in range(-80,31):
            total=max(-width,min(width,qd+q0))
            a=(1+math.sqrt(1-4*(.01-(total-qd)/400)))/2
            points.append((qd,math.hypot(a,.1)))
        series.append(points)
        obs=[(r["load"],r["actual"]["vm_pu"]) for r in rows if r["limits"] and r["arm"]==arm and r["order"]==order]
        if len(obs)!=4:
            raise ValueError("the figure requires four measured points on each curve")
        series.append(sorted(obs))
    plot.data=series
    from reportlab.graphics.widgets.markers import makeMarker
    for i,color in enumerate(palettes):
        line=plot.lines[2*i]
        line.strokeColor=color
        line.strokeWidth=1.5
        if i==1:
            line.strokeDashArray=[3,2]
        obs=plot.lines[2*i+1]
        obs.strokeColor=None
        obs.symbol=makeMarker(("Circle","Square","Diamond")[i])
        obs.symbol.size=3.5
        obs.symbol.fillColor=color
        obs.symbol.strokeColor=color
    d.add(plot)
    d.add(String(41,147,"Bus 2 voltage (pu)",fontName="Helvetica",fontSize=8,fillColor=GRAY))
    d.add(String(172,6,"Reactive demand at bus 2 (MVAr)",fontName="Helvetica",fontSize=8,fillColor=GRAY))
    for y,color,txt in ((126,RUST,"Small first"),(110,GRAY,"Large first"),(94,BLUE,"Equivalent")):
        d.add(Line(439,y,453,y,strokeColor=color,strokeWidth=1.5))
        d.add(String(457,y-2.5,txt,fontName="Helvetica",fontSize=7.3,fillColor=color))
    n.y-=158
    renderPDF.draw(d,n.c,47,n.y)
    n.y-=4


def make(out,layout,observations):
    n=load_layout(layout)(out)
    n.c.setTitle("When equivalent generator records change an AC benchmark")
    n.c.setSubject("Fixed-dispatch AC controls, source identities and cross-engine validation")
    n.new("Question and external benchmark results")
    n.title("When equivalent generator records change an AC benchmark")
    n.para("A benchmark can mark a solver as disagreeing even when the underlying grid has not changed. We tested a precise example: split one generator into two available units at the same electrical bus and voltage target, preserving total injections and reactive capability. Two published networks changed their direct-import comparison with MATPOWER solely because the smaller unit appeared first.")
    n.h("Where the comparison changed")
    n.table(["Source and endpoint","Original","Small unit first","Equivalent preparation"],[
      ("30-bus, bus 2 voltage","1.000000 pu","0.989402 pu","1.000000 pu"),
      ("30-bus, bus 2 generation","31.998982 MVAr","7.500000 MVAr","31.998982 MVAr"),
      ("118-bus, bus 1 voltage","0.955000 pu","0.956739 pu","0.955000 pu"),
      ("118-bus, bus 1 generation","-3.103908 MVAr","-0.625000 MVAr","-3.103908 MVAr")],[173,105,115,123])
    n.para("The largest branch change was 17.622616 MVAr on the sending end of branch 1-2 in case30 and 1.517733 MVAr on the receiving end of branch 1-3 in case118. Putting the larger unit first restored agreement. MATPOWER stayed invariant across representations. On case9 and case39, both import paths preserved the measured network quantities.")
    n.h("Population and unavailable results")
    n.para("Two cohorts were fixed before inspection. Each contained three named sources, three representations, two control profiles, and three native paths. Of 108 attempted outcomes, 84 returned measurements. The published case14 and case57 files use zero nominal kV. MATPOWER solved both; the direct and equivalent pandapower attempts failed on those inputs. We retained all 24 unavailable outcomes. Among 24 available comparisons against MATPOWER, the direct importer passed 22 and the equivalent passed all 24.")
    n.link("Registered cohorts, full-state receipts and executable verifier",BASE+"/transfer")
    n.new("Analytic explanation and measurable prediction")
    n.title("An early reactive limit explains a converged wrong answer")
    n.para("At a common-target PV bus, the network sees the sum of real and reactive injections. If each available generator can independently choose Q within its finite interval, the feasible aggregate interval runs from the sum of the minima to the sum of the maxima. This follows by adding intervals. At a bound, the voltage can depart from its target. With local control and fixed dispatch, replacing the group by that interval preserves the bus constraints. Individual Q still requires an allocation rule.")
    n.para("In a lossless two-bus circuit on a 100 MVA base, V1=1, X=0.25 pu and P2=40 MW give Im(V2)=0.1. At the target |V2|=1.04, bus 2 sends 18.567543 MVAr into the line. For reactive load Qd, the machines must supply Qd+18.567543. If total generation clamps at a bound, the positive-real voltage root solves a squared minus a plus 0.01 equals (Qbound-Qd)/400. This predicts both the intended and the prematurely clamped solutions.")
    figure(n,json.loads(observations.read_bytes())["rows"])
    n.para("Lines are circuit predictions. Markers are native solutions at four registered demands. The stock importer treats the other machine as a fixed injection. A 5 MVAr regulating range on either side of zero gives only a 10 MVAr target-holding demand interval. Placing the 40 MVAr machine first widens it to 80 MVAr. Both machines together provide 90 MVAr. All 36 near-boundary measurements agreed with the predicted mode and electrical outputs. These widths describe this circuit under these assumptions.",9.3)
    n.h("What bus agreement misses")
    n.para("With Q limits disabled, all eight ordinary converter outputs agreed with the bus and terminal reference, and none agreed with the specified machine Q allocation. With Q limits enforced only two of eight agreed at network level. The equivalent passed all sixteen network and machine comparisons. Unit outputs reconstruct MATPOWER's finite-range sharing convention. They are not independent meter readings.")
    n.link("Independent MATPOWER results and equations",BASE+"/reference")
    n.link("Predicted switching boundaries and native measurements",BASE+"/boundaries")
    n.new("Comparator controls and recorded prior work")
    n.title("A comparison can also fail in the validator")
    n.para("A separate experiment perturbed reported quantities individually while keeping the solved electrical state fixed. The tested native checker applied some tolerances across groups of columns with different units. For example, an angle deviation of three millionths of a degree was within the configured angular tolerance but still caused rejection under the voltage-magnitude threshold.")
    n.table(["Controlled validator decisions, one mixed-role circuit","Mismatches / 24"],[
       ("Original upstream development revision","14"),
       ("After the two source fixes in the prior release","12"),
       ("With an additional comparison specific to each field","0")],[366,150])
    n.para("In a separate six-source transfer, four native cases solved on the original inputs. Rounding only their reference voltage angles to five decimal degrees produced differences below the declared angular tolerance in every case. The earlier two-patch implementation rejected all four. The field-specific change accepted all four. Case14 and case57 remained unassessed on their original files. Positive-kV controls are reported as an explicitly separate sensitivity analysis.")
    n.h("Does this generator behavior transfer to PowerArena's software route?")
    n.para("PowerIO 0.12.5 can emit two native pandapower regulating generators at the same bus. On pandapower 3.5.6, the PowerIO route agreed with MATPOWER on all sixteen network and unit comparisons for the two-bus study. The direct importer on the exact same 3.5.6 installation passed two of eight network comparisons with limits enabled. The native JSON export thus supplies a working alternative on these fixtures. The new offline study does not attribute the direct-import behavior to the hosted platform.")
    n.para("Prior discussion in pandapower issue 2685 documented the first-generator classification and the fixed reactive output of additional machines. The contribution here is the quantified switching mechanism, a representation-induced benchmark reversal, scoped correction and comparisons against both circuit equations and an existing successful converter.")
    n.link("Per-quantity patch and all measured controls",BASE+"/identity")
    n.link("Matched PowerIO and direct routes",BASE+"/powerio")
    n.link("Prior contributor discussion","https://github.com/e2nIEE/pandapower/issues/2685")
    n.new("Structural census, qualification and limitations")
    n.title("What the public data can establish")
    n.para("An exhaustive structural census used the 66 root typical-operations cases in PGLib-OPF v23.07. Forty-three files contained at least one PV bus with available generators at a common voltage target and unequal positive reactive capability widths, spanning 2,561 buses. A separate indicator found an offline generator listed first at 365 regulated buses across 26 sources. One indicator concerns multiple available machines; the other concerns an unavailable first machine. Neither count measures operational errors or prevalence in utilities.")
    n.para("Input hashes, selection rules, explicit negative cases and family/topology identities accompany the census. The release index separately identifies follow-up studies on untouched public files and original-source abstentions. A structural match establishes that a representation occurs. A claim about its effect also needs a solved control and reference on the same input.")
    n.h("An untouched 73-bus network")
    n.para("In PGLib case73, four online machines already share bus 101. Reversing only those four original rows moved the limited-profile direct result from 20.0 to 42.5 MVAr at that bus and changed a receiving-end branch reading by 11.4353 MVAr. The direct importer solved both. MATPOWER failed both limited-profile runs, and the default equivalent declined the parallel reference at bus 113. This establishes sensitivity to row order without assigning either limited solution as the correct grid state. A separate original-file comparison on seven other registered sources yielded zero complete primary comparisons; the status table retains all failures.")
    n.link("Original 73-bus measurements",BASE+"/natural_pv")
    n.para("In a post hoc four-arm test on two converged files, the direct converter energized four offline transformers on Poland-2736sp and two on EPIGRIDS-7336. On Poland, fixing branch status alone left a 2.92585 pu terminal discrepancy. Combining status and generator-role fixes reduced the maximum across 3,504 branches to 5.64e-12 pu. On EPIGRIDS, correcting status alone gave 7.69e-12 pu. The original seven-source denominator is unchanged.",9.4)
    n.link("Branch service-status and generator-selection interventions",BASE+"/census/natural")
    n.h("Reproduction")
    n.para("The PV capability kit executes an actual fixed-dispatch solve from a MATPOWER v2 JSON case, returns the original bus and branch identities, and labels which unit readings were reconstructed. The separate converter-conformance kit applies three candidate production patches to a pinned upstream checkout. A fresh runner unpacked the kit and exercised the deliberately modified readings and the upstream PPC import test module. A fixture reference correction is separate from all production changes.")
    n.h("Interpretation")
    n.para("The synthetic proof assumes co-located local regulation, a common target, a single fixed dispatch and continuous rectangular reactive limits. It does not establish optimal or dynamic behavior, equilibrium uniqueness, real plant participation factors or a grid's stability margin. Public networks can share lineage. The six named split-study cases are a transfer test, not a random sample. The tools and results are distributed by the contributor fork; external adoption and peer review are separate outcomes.")
    n.link("Full study, cases, patches, native receipts and limitations",BASE)
    n.link("PGLib study roster and exposure counts",BASE+"/census")
    n.link("MATPOWER AC power-flow formulation","https://matpower.app/manual/matpower/ACPowerFlow.html")
    n.link("Download the tested release assets","https://github.com/SufianTA/PowerAgentBench/releases/tag/"+TAG)
    n.end()
    n.c.save()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--layout",type=Path,default=HERE.parent/"generalization/make_note.py")
    p.add_argument("--observations",type=Path,default=HERE/"aggregate/native.json")
    a=p.parse_args()
    make(a.output,a.layout,a.observations)
