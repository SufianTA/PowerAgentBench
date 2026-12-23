"""Regenerate the seven-page report from the frozen numerical ledgers and published text."""
import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle

HERE = Path(__file__).resolve().parent
PROGRAM = HERE.parent
PRIOR = PROGRAM.parent / 'adapter_revision_trial'
REPO = 'https://github.com/SufianTA/PowerAgentBench'
BRANCH = 'gridwork-acpf-solver-v1'
ROOT = f'{REPO}/tree/{BRANCH}/gridwork-acpf'
INK, TEAL, MUTED, LINE, GOLD = [colors.HexColor(v) for v in ['#152a36','#00655e','#465d66','#bfd1d0','#b06329']]
W,H = LETTER
BODY = ParagraphStyle('body',fontName='Times-Roman',fontSize=12.3,leading=16.7,textColor=INK)
SMALL = ParagraphStyle('small',fontName='Helvetica',fontSize=9.2,leading=13.5,textColor=MUTED)
SC = ParagraphStyle('cell',fontName='Helvetica',fontSize=9.4,leading=13.6,textColor=INK)

class Paper:
    def __init__(self, filename):
        self.c = Canvas(str(filename),pagesize=LETTER,invariant=1)
        self.c.setCreator('PowerGrid reproducible research build');self.c.setSubject('Concealed diagnosis, native replication and an adapter release')
        self.c.setTitle('Diagnosing disagreement in AC power-flow exports')
        self.c.setAuthor('PowerGrid project technical note')
        self.n = 0
    def page(self, section, title):
        if self.n: self.finish()
        self.n += 1
        self.y = 738
        c=self.c
        c.setFont('Helvetica-Bold',9); c.setFillColor(TEAL)
        c.drawString(50,752,'POWERGRID  /  RESEARCH ENGINEERING')
        c.setFont('Helvetica',9); c.drawRightString(562,752,section.upper())
        c.setStrokeColor(LINE); c.line(50,738,562,738)
        self.y=715
        self.para(title,ParagraphStyle('title',fontName='Times-Bold',fontSize=27,leading=31,textColor=INK),12)
    def finish(self):
        if self.y<53: raise ValueError(f'Page {self.n} overflow: {self.y}')
        c=self.c; c.setStrokeColor(LINE); c.line(50,46,562,46)
        c.setFillColor(MUTED);c.setFont('Helvetica',8.5)
        c.drawString(50,31,'PROJECT TECHNICAL NOTE     /     23 DECEMBER 2026')
        c.drawRightString(562,31,f'{self.n} / 7')
        c.showPage()
    def save(self):
        self.finish(); self.c.save()
    def para(self,text,style=BODY,gap=10):
        p=Paragraph(text,style); _,height=p.wrap(512,720)
        p.drawOn(self.c,50,self.y-height);self.y-=height+gap
    def h(self,text):
        self.para(text,ParagraphStyle('h',fontName='Helvetica-Bold',fontSize=12.3,leading=16,textColor=TEAL),4)
    def table(self,rows,widths):
        items=[[Paragraph(escape(str(x)), SC) for x in row] for row in rows]
        t=Table(items,colWidths=widths)
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dcece8')),
             ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f2f6f5')]),
             ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('TOPPADDING',(0,0),(-1,-1),6),
             ('BOTTOMPADDING',(0,0),(-1,-1),6),('LEFTPADDING',(0,0),(-1,-1),7),
             ('RIGHTPADDING',(0,0),(-1,-1),5)]))
        _,h=t.wrap(512,720);t.drawOn(self.c,50,self.y-h);self.y-=h+12
    def link(self,label,url):
        self.para('<a color="#00655e" href="'+escape(url)+'">'+escape(label)+'</a>', SMALL,5)
    def chart(self,methods):
        c=self.c
        labels=[('convergence','Convergence'),('voltage','Voltage agreement'),
                ('physics_without_terminals','Physics without terminals'),('physics','Full physics')]
        self.h('Figure 1. Correct three-way decisions on the same 24 inputs')
        for k,label in labels:
            n=methods[k]['correct'];self.y-=18
            c.setFont('Helvetica',10);c.setFillColor(INK);c.drawString(52,self.y,label)
            c.setFillColor(colors.HexColor('#e4eceb'));c.rect(221,self.y-1,264,9,fill=1,stroke=0)
            c.setFillColor(TEAL if k=='physics' else colors.HexColor('#729997'));c.rect(221,self.y-1,11*n,9,fill=1,stroke=0)
            c.setFillColor(INK);c.drawString(496,self.y,str(n)+' / 24')
        self.y-=22

def load(path):
    return json.loads(path.read_bytes())

def main(dest):
    score=load(PROGRAM/'challenge/score.json')
    panel=load(PROGRAM/'panel/ledger.json')
    host=load(PRIOR/'hosted_rts/source_residuals.json')['hosted_to_local']['pandapower']
    m=score['methods']; cases=panel['sources']; pairs=panel['pairs']; cells=panel['cells']
    assert len(cells)==24 and len(pairs)==12 and score['test_cases']==24
    doc=Paper(dest)
    doc.page('Research question','Diagnosing disagreement in AC power-flow exports')
    doc.para('A concealed challenge, a six-network comparison and a tested adapter correction',ParagraphStyle('sub',fontName='Helvetica',fontSize=14,leading=19,textColor=TEAL),15)
    doc.h('Abstract')
    doc.para('A converged power-flow result can represent a different circuit, omit equipment or report a wrong branch flow. Conversely, two valid states can have different voltages. We tested whether reconstructing the source circuit makes those distinctions actionable for adapter reviewers. Separate agents froze 24 challenge cases and four decision rules. A second experiment ran native MATPOWER 8.1 and the PowerGrid solver on six additional public networks under two control profiles.')
    doc.para(f"All {m['physics']['correct']} concealed verdicts matched the answer key. The most-violated constraint identified the altered component in {m['physics']['inconsistent_primary_located']} of eight erroneous numerical exports. Removing terminal reports reduced correct verdicts to {m['physics_without_terminals']['correct']}; convergence alone yielded {m['convergence']['correct']}. All {len(cells)} native solves converged. Four outputs from the same French case were outside the shared auditor's source contract. One of the twelve paired operating points exceeded a registered materiality threshold.")
    doc.para('The public RTS-24 regression reproduces a concrete benefit of separating numerical agreement from source consistency. An orientation-preserving transformer correction brought a local conversion into agreement with two hosted reference outputs. That was a pre-existing finding reproduced here. The new contributions are the sealed diagnostic trial, its terminal ablation, the additional native panel and the released revision-review tool.')
    doc.h('Interpretation')
    doc.para('A terminal witness can justify rejecting an export while leaving the mechanism unresolved. A correct abstention can be more informative than agreement between two converged engines. These experiments support scoped regression testing on named inputs. They do not estimate error prevalence on a production fleet.')
    doc.h('Relation to prior work')
    doc.para('MATPOWER and pandapower supply independent implementations of established AC network equations. PowerModels.jl compares formulations under shared problem specifications. This study examines a different unit of analysis: a particular exported state, including source identity, control scope and terminal reporting. The comparison makes no claim of priority for residual-based checking.',SMALL)
    doc.para('PowerGrid project technical note. Automated execution and internal review. Human validation of usability, institutional endorsement and independent peer review remain open.',SMALL)
    doc.page('Study design','Separate the verdict, location and cause')
    doc.h('Three evidence sets')
    doc.para('The manufactured test has 24 rows from two small AC networks. Eight are supported and valid, eight contain an identifiable numerical error, and eight lack enough supported information for a verdict. The native panel instead uses six existing networks with unknown outcomes. The historical RTS-24 archive supplies a third comparison whose circuit and hosted solver versions are known. These sets answer different questions and have separate denominators.')
    doc.h('Four methods on identical inputs')
    doc.table([['Method','Question actually tested'],['Convergence flag','Did the exporter report convergence? Missing or false flags lead to abstention.'],['Paired voltage magnitude','Do magnitudes agree with a reference within 1e-6 pu after joining source bus IDs?'],['Source physics, terminal ablation','Do network, bus, generation, regulator and slack checks pass when observed branch reports are withheld?'],['Full source physics','Do the same checks pass, including reported source-oriented power at both ends of each branch?']], [156,356])
    doc.para('For a supported state, the source evaluator reconstructs complex branch currents from the original network and candidate voltages. The terminal check compares the reported P and Q to the real and imaginary parts of V times conjugate current on the case base. The two ends carry separate signs and losses. A bus-aggregate check can hide differences between two parallel circuits. Power thresholds in the diagnostic ablation use 1e-6 on the system base. The native panel uses separate, higher reporting thresholds.')
    doc.h('What was concealed')
    doc.para('The curator committed hashes of the case batch, oracle and generator before releasing opaque case IDs. The diagnostic agent committed four predictions per case before the oracle was revealed. The numerical reference was cross-checked by an independently coded Cartesian root solve from the same team. Both roles use one provider and shared infrastructure. The trial was role-separated, with no independent human examiner.')
    doc.link('Frozen method and challenge protocols, plus immutable predictions',ROOT+'/research/lab_program/challenge')
    doc.page('Concealed challenge','Terminal reporting explains five extra correct verdicts')
    doc.chart(m)
    doc.table([['Method','False admit /16','False reject /8','Abstain on unsupported /8','Located faults /8','Time (us)']]+
        [[lab,m[k]['false_accept_unsafe'],m[k]['false_reject_valid'],m[k]['unsupported_abstained'],m[k]['inconsistent_primary_located'],f"{m[k]['per_case_repeat_median_us']['median']:.2f}"] for k,lab in [('convergence','Flag'),('voltage','Voltage'),('physics_without_terminals','No terminals'),('physics','Full physics')]],
        [105,74,68,105,82,78])
    doc.para('The four extra numerical errors detected by the full checker concerned branch reporting. A fifth additional correct decision was an abstention for incomplete branch data. In C09 an export interchanged parallel-circuit results. At one sending end the original circuit required 51.03 MW and the export reported 31.53 MW. The full method detected it even though the aggregate at the bus remained consistent.')
    doc.para('The counterexample was C14. A stale voltage magnitude at bus 55 produced the strongest physical violation at a branch terminal, with roughly 9.91 MVAr discrepancy. The voltage comparator located the altered bus. That same comparator wrongly rejected C04, a distinct exact AC solution. The maximum residual locates a violated equation. It does not in general identify where a defect entered the software.')
    doc.para('Timing is the median across cases of the median over 11 warm method calls. Input loading, system startup and network latency are excluded. Early abstention changes code paths. Across matched rows, full physics took longer on 15 of 24, including all eight numerical faults. Median paired full-minus-ablated time was +3.53 us. The separate marginal medians in the table answer a different question.',SMALL)
    doc.link('Per-case CSV, confusion matrices, answer key and original timing records',ROOT+'/research/lab_program/challenge')
    doc.page('Native comparison','One of twelve operating-point pairs diverged materially')
    doc.para('The project-level holdout contained six MATPOWER 8.1 case names absent from the pinned project and workflow text. Selection emphasized topology and size. Some networks share families with earlier data. Native MATPOWER under Octave and the shipped PowerGrid Python CLI each ran one basic and one reactive-limit profile. All converged. The common PowerGrid auditor, pinned before this trial, admitted twenty outputs and abstained on four.')
    rows=[['Network','Buses','Max |dV| basic, pu','Max |dV| Q limits, pu','Max end |dP or dQ|, Q limits, pu']]
    for k in ('case10ba','case74ds','case1197','case59','case2737sop','case2848rte'):
        basic,qlim=sorted((v for v in pairs if v['case']==k),key=lambda v:v['profile'])
        rows.append([k,cases[k]['buses'],f"{basic['max_vm_pu']:.2e}",f"{qlim['max_vm_pu']:.2e}",f"{qlim['max_terminal_component_pu']:.2e}"])
    doc.table(rows,[100,59,103,112,138])
    doc.para('Materiality was prespecified as a bus-voltage difference exceeding 1e-4 pu or a branch-end active or reactive component exceeding 1e-3 pu. Eleven pairs were below both. The French Q-limit pair exceeded both. The largest voltage difference was at bus 19. The largest power component was receiving-end Q on original branch row 5 (1710 to 3). Its 0.02787794 pu amounts to 2.78779 MVAr on 100 MVA base.')
    doc.h('Predictions that failed')
    doc.para('Basic-profile convergence and pairwise agreement held, but admission on every basic input did not. For the French system the original case labels bus 172 as regulated while its only generator is offline. The common auditor abstained for both engines, under both profiles. The forecast of a Q-limit admission or convergence difference between engines on at least one transmission case also failed. A voltage difference and a difference in verdicts are separate observations.')
    doc.para('The first transport attempt failed on four Australian cells because an unused infinite Pmax could not be serialized. The corrected transport retained its meaning and reran the same cases. All three distribution networks have no PV controllers; the Australian case has no finite online Q bounds. Only two panel networks substantially exercise finite PV limits. Nominal iteration settings are not a matched total work budget across repeated Q-limit solves.',SMALL)
    doc.link('Initial attempt, complete final ledger, source digests and protocol',ROOT+'/research/lab_program/panel')
    doc.page('Causal investigation','What the French discrepancy can establish')
    doc.para('The prespecified ranking chose case2848rte under Q limits. Both engines converged. They agreed in the basic profile to 1.94e-10 pu in magnitude and 5.58e-9 pu in a terminal component; enforcing reactive limits increased the corresponding pair differences to 8.35e-4 and 2.79e-2 pu. The source declaration that blocks the auditor is shared by both profiles. Its presence alone cannot explain why the paired discrepancy appears only in one.')
    iv=load(PROGRAM/'panel/interventions.json')['interventions']
    rows=[['Original case or controlled change','Max |dV|, pu','Largest end-component gap, pu']]
    obs=panel['hardest']['pair']
    rows.append(['Published source, Q limits',f"{obs['max_vm_pu']:.3g}",f"{obs['max_terminal_component_pu']:.3g}"])
    for name,label in [('orphan_pv_as_pq','Retype 25 orphan PV buses'),('relax_pv','Widen non-reference PV ranges'),('relax_reference','Widen reference row 548 only'),('relax_both','Widen both groups')]:
        obs=iv[name]['pair']
        rows.append([label,f"{obs['max_vm_pu']:.3g}",f"{obs['max_terminal_component_pu']:.3g}"])
    doc.table(rows,[240,115,157])
    doc.h('A declaration and a control constraint have different effects')
    doc.para('Reclassifying all 25 PV buses lacking an online machine as PQ left both engines’ reported physical vectors unchanged at recorded precision. The checker could then assess the outputs against its fixed-slack contract, flagging MATPOWER and admitting PowerGrid. In a separate intervention on the original input, widening only generator row 548 at original reference bus 1759 reduced the voltage gap from 8.35e-4 to 2.82e-9 pu. Its original reactive capability was -1 to +1 MVAr. Changing this limit was sufficient to collapse the discrepancy for this operating point.')
    doc.h('A two-bus witness for the active-power difference')
    doc.para('Hold the external boundary phasor fixed separately for each candidate and retain the local branch at bus 19. The reduced terminal calculation gives 10.728368 MW for the MATPOWER state and 12 MW for PowerGrid against the original 12 MW schedule. Both supply 0.9 MVAr. The reduced calculation preserves the local schedule discrepancy conditional on each boundary. It does not predict the remote boundary or the switching sequence of the full network.')
    doc.para('The native MATPOWER trace confirmed the sequence: bus 1759 was initially the reference, bus 19 briefly took over, and bus 2578 was the final reference. Bus 19 ended as PQ at Qmin. Widening row 548 eliminated both switches and restored its 12 MW schedule. The result concerns compatibility with the declared fixed-reference policy; a different policy can legitimately select another reference.',SMALL)
    doc.link('Recorded intervention inputs, paired results and evidentiary limits',ROOT+'/research/lab_program/panel')
    doc.page('Independent reference','A circuit-preserving correction on IEEE RTS-24')
    doc.para('The historical reference test compared two separate native pandapower releases (3.5.5 and 3.5.6) and, separately, the installed hosted MATPOWER 8.1 and pandapower 3.5.6. The hosted comparison here is for the basic profile. All original AC source fields used by the evaluator agreed between the local and uploaded case. Independent joins covered 24 buses, 33 generator rows and 38 branches.')
    old=host['native_defaults_3.5.6'];fixed=host['native_tap_normalized_3.5.6']
    doc.table([['Against hosted pandapower','Default local conversion','After tap correction'],
        ['Largest bus magnitude gap, pu',f"{old['max_vm_pu']:.8f}",f"{fixed['max_vm_pu']:.2e}"],
        ['Largest end-P gap, MW',f"{old['max_abs_p_mw']:.6f}",f"{fixed['max_abs_p_mw']:.2e}"],
        ['Largest end-Q gap, MVAr',f"{old['max_abs_q_mvar']:.6f}",f"{fixed['max_abs_q_mvar']:.2e}"]],[205,155,152])
    doc.h('Why restoring the turn ratio alone is insufficient')
    doc.para('For an uncharged, unshifted transformer with real tap t at the from end and series admittance y, the two diagonal terms are y/(t squared) and y, and the cross terms both equal -y/t. Reversing the row must exchange the diagonal terms while preserving the cross terms. The reciprocal tap and a new series impedance equal to t squared times the old impedance achieve that identity. In a manufactured 100 MVA branch at t=1.08, reversing the tap alone moved an end power by 8.36 MVA. The complete transformation preserved it to within 3.02e-14 MVA.')
    doc.para('The five transformer records were localized using the same fixed phasors for each electrical model. Solving the changed model propagated its effect to line 7-8. Its sending end reported 49.35068 MVAr under default conversion and 26.83961 MVAr after correction. The external hosted run provided the latter value. In a fresh environment the private archive and published code reproduced all fields of the original numerical receipt. This was a fresh analysis of prior hosted outputs, not a second hosted execution.')
    doc.para('The supported correction handles the tested unshifted, uncharged reversed transformers. Grouping colocated PV generators is a distinct, opt-in change of control policy. Bus-level capability cannot establish how individual machines dispatched reactive power.',SMALL)
    doc.link('MATPOWER manual, branch model and current convention','https://matpower.app/manual/matpower/Branches.html')
    doc.link('Independent hosted reference, source reconciliation and raw-value definitions',ROOT+'/research/adapter_revision_trial/hosted_rts')
    doc.page('Transfer and limitations','How a maintainer can use the result')
    doc.h('Released procedure')
    doc.para('Run the portable RTS-24 intake on a fresh checkout, then substitute a source-aligned output for a new adapter revision. Preserve the case, source identities, both versions and raw outputs. For a new investigation, obtain a physical verdict and an element-level witness first; then test a single hypothesized change. A correct abstention is useful when the source model declares equipment outside the checker contract.')
    doc.h('Handoff evidence')
    doc.para('A new AI participant received two outputs on a public six-bus case and CLI help. It accepted A and rejected B, locating a +6.125 MVAr error at bus 5 on the receiving end of branch 8. It reported expected -26.095044 and observed -19.970044 MVAr. The initial diagnosis took 16.627 seconds on its own timer, including 8.407 seconds of setup. Its friction report led to a shared-source command. This single internal assisted-tool observation provides no measured human time savings or baseline comparison.')
    doc.h('Boundaries of the evidence')
    doc.para('The secret answer key was prepared by a separate agent on the same provider. Eight valid, eight faulty and eight unsupported exports are a design choice. Some controls are intentionally close to the implemented contract. The panel contains only six selected networks; four French abstentions share one source ambiguity. The largest physical witness can be a downstream symptom. An accepted point is consistent at tolerance; this proves neither uniqueness, stability nor existence of a nearby exact solution.')
    doc.h('Independent replication target')
    doc.para('In a counterbalanced review, ask engineers to investigate matched cases once with ordinary solver summaries and once with the reviewer. Record correct component, correct causal claim, time to first justified answer and unsupported confidence. Hold both case construction and adjudication outside the software team. The candidate must defend an unfamiliar variant live to establish personal technical ownership.')
    doc.link('Sealed experiment, per-case data and reproducible figure',ROOT+'/research/lab_program/challenge')
    doc.link('Version comparison tool, usage and supported controls',ROOT+'/adapter_review')
    doc.link('Source fixture, portable maintainer intake and expected values',ROOT+'/research/lab_program/contribution')
    doc.link('Zimmerman, Murillo-Sanchez and Thomas. MATPOWER. IEEE Transactions on Power Systems (2011).','https://matpower.org/citing/')
    doc.link('Thurner et al. pandapower. IEEE Transactions on Power Systems (2018).','https://www.pandapower.org/references/')
    doc.link('Coffrin et al. PowerModels.jl. Power Systems Computation Conference (2018).','https://doi.org/10.23919/PSCC.2018.8442948')
    doc.save()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    main(parser.parse_args().output)
