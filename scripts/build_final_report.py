"""Fill the supplied AIN Word template using measured Project 06 results.

python scripts/build_final_report.py
Install optional authoring dependency: pip install -r requirements-report.txt
The 15 body pages use explicit logical page breaks and the template's A4 layout.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import csv
import json
import math
from pathlib import Path
import statistics

from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'docs/final_report_assets'
MATH='http://schemas.openxmlformats.org/officeDocument/2006/math'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata',type=Path,default=ROOT/'submission_metadata.json')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    meta=json.loads(args.metadata.read_text())
    prefix=f"{meta['class_code']}_G{meta['group']:02d}_P{meta['project']:02d}"
    report_dir=ROOT.parent/'report' if ROOT.name=='code' and ROOT.parent.name==prefix else ROOT/'report'
    output=args.output or report_dir/f'{prefix}_report.docx'
    results=json.loads((ROOT/'results/results.json').read_text())
    if results['protocol']['additional_seeds'] != list(range(1000,1100)):
        raise SystemExit('Report narrative requires the supplied 100-seed experiment. Rerun experiment.py --seeds 100.')
    runs=list(csv.DictReader((ROOT/'results/multiseed_runs.csv').open()))
    midterm=json.loads((ROOT/'results/midterm_evidence.json').read_text())
    if sum(m['contribution_percent'] or 0 for m in meta['members']) != 100:
        raise SystemExit('Confirmed member contribution percentages must sum to 100')
    d=Document(ROOT/'docs/final_report_template.docx')
    # Retain the actual cover, section layouts, logo relationships and styles.
    # Rebuilding a lookalike cover drops institutional artwork and positioning.
    template_sections=[deepcopy(s._sectPr) for s in d.sections]
    template_table_properties=deepcopy(d.tables[2]._tbl.tblPr)
    cover_content=[]
    for child in d._element.body:
        if child.tag==qn('w:p') and child.find('./'+qn('w:pPr')+'/'+qn('w:sectPr')) is not None:
            break
        cover_content.append(deepcopy(child))
    if not any(node.xpath('.//w:drawing') for node in cover_content):
        raise SystemExit('The supplied template cover must contain its original logo')
    body=d._element.body
    for child in list(body):
        body.remove(child)
    for child in cover_content:body.append(child)
    body.append(deepcopy(template_sections[0]))

    def replace_text(element,old,new):
        for node in element.xpath('.//w:t'):
            if old in (node.text or ''):node.text=node.text.replace(old,new)

    replace_text(body,'[PROJECT TITLE]','CAMPUS CROWD STATE ESTIMATOR')
    replace_text(body,'[P00]',f"P{meta['project']:02d}")
    replace_text(body,'[G00]',f"G{meta['group']:02d}")
    replace_text(body,'[CLASS CODE]',meta['class_code'])
    replace_text(body,'[Month YYYY]','November 2026')
    for row,member in zip(d.tables[0].rows[1:],meta['members']):
        replace_text(row.cells[1]._tc,'[Full name]',member['name'])
        replace_text(row.cells[2]._tc,'[Student ID]',member['student_id'])
        if member['student_id'] != meta['representative_student_id']:
            replace_text(row.cells[1]._tc,'*','')
        elif '*' not in row.cells[1].text:
            row.cells[1].paragraphs[0].runs[-1].text+='*'

    def template_section(index):
        d.add_section(WD_SECTION_START.NEW_PAGE)
        body.replace(body.sectPr,deepcopy(template_sections[index]))
        return d.sections[-1]
    headings=[];figure_number=0;table_number=0;equation_number=0;body_page=0;pending_break=False

    def p(text='',style=None):
        nonlocal pending_break
        paragraph=d.add_paragraph(text,style)
        if paragraph._p.getprevious() is not None and paragraph._p.getprevious().tag==qn('w:tbl'):
            paragraph.paragraph_format.space_before=Pt(6)
        if pending_break:
            paragraph.paragraph_format.page_break_before=True
            pending_break=False
        paragraph.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
        return paragraph
    def heading(text,level=1):
        nonlocal pending_break
        paragraph=d.add_paragraph(text,f'Heading {level}')
        if pending_break:
            paragraph.paragraph_format.page_break_before=True
            pending_break=False
        paragraph.alignment=WD_ALIGN_PARAGRAPH.LEFT
        bookmark=f'h_{len(headings)+1}'
        start=OxmlElement('w:bookmarkStart');start.set(qn('w:id'),str(100+len(headings)));start.set(qn('w:name'),bookmark)
        end=OxmlElement('w:bookmarkEnd');end.set(qn('w:id'),str(100+len(headings)))
        paragraph._p.insert(0,start);paragraph._p.append(end)
        headings.append((text,level,body_page,bookmark))
        return paragraph
    def page():
        nonlocal body_page,pending_break
        if body_page:
            pending_break=True
        body_page+=1
    def field(paragraph,instruction,display):
        begin=OxmlElement('w:fldChar');begin.set(qn('w:fldCharType'),'begin')
        instr=OxmlElement('w:instrText');instr.set(qn('xml:space'),'preserve');instr.text=' '+instruction+' '
        sep=OxmlElement('w:fldChar');sep.set(qn('w:fldCharType'),'separate')
        end=OxmlElement('w:fldChar');end.set(qn('w:fldCharType'),'end')
        paragraph.add_run()._r.append(begin);paragraph.add_run()._r.append(instr);paragraph.add_run()._r.append(sep)
        paragraph.add_run(str(display));paragraph.add_run()._r.append(end)
    def caption(kind,text):
        nonlocal figure_number,table_number
        if kind=='Figure':figure_number+=1;number=figure_number
        else:table_number+=1;number=table_number
        paragraph=d.add_paragraph(style='Caption')
        paragraph.alignment=WD_ALIGN_PARAGRAPH.CENTER
        paragraph.add_run(kind+' ');field(paragraph,'SEQ '+kind+' \\* ARABIC',number);paragraph.add_run(': '+text)
        paragraph.paragraph_format.keep_with_next=(kind=='Table')
        return paragraph
    def table(headers,rows,widths,caption_text=None):
        if caption_text:caption('Table',caption_text)
        t=d.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
        t._tbl.replace(t._tbl.tblPr,deepcopy(template_table_properties))
        t.autofit=False
        for cell,width in zip(t.columns,widths):cell.width=Cm(width)
        for c,text,width in zip(t.rows[0].cells,headers,widths):c.text=str(text);c.width=Cm(width)
        for row in rows:
            cells=t.add_row().cells
            for c,text,width in zip(cells,row,widths):c.text=str(text);c.width=Cm(width)
        for ri,row in enumerate(t.rows):
            trpr=row._tr.get_or_add_trPr();trpr.append(OxmlElement('w:cantSplit'))
            if ri==0:trpr.append(OxmlElement('w:tblHeader'))
            for ci,cell in enumerate(row.cells):
                cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                for paragraph in cell.paragraphs:
                    # The supplied template has a separate 11 pt Table Text style.
                    paragraph.style=d.styles['Table Text']
                    for run in paragraph.runs:run.bold=(ri==0)
        return t
    def picture(name,width_cm,caption_text):
        paragraph=d.add_paragraph();paragraph.alignment=WD_ALIGN_PARAGRAPH.CENTER
        if paragraph._p.getprevious() is not None and paragraph._p.getprevious().tag==qn('w:tbl'):
            paragraph.paragraph_format.space_before=Pt(6)
        paragraph.paragraph_format.keep_with_next=True
        inline=paragraph.add_run().add_picture(str(ASSETS/name),width=Cm(width_cm))
        docpr=inline._inline.docPr;docpr.set('descr',caption_text)
        caption('Figure',caption_text)
    def equation(text,frac=None):
        nonlocal equation_number
        equation_number+=1
        paragraph=p();paragraph.paragraph_format.line_spacing=1.1
        paragraph.paragraph_format.tab_stops.add_tab_stop(Cm(7.5),WD_TAB_ALIGNMENT.CENTER)
        paragraph.paragraph_format.tab_stops.add_tab_stop(Cm(16),WD_TAB_ALIGNMENT.RIGHT)
        paragraph.add_run('\t')
        def atom(value,plain=False):
            r=OxmlElement('m:r')
            if plain:
                prop=OxmlElement('m:rPr');sty=OxmlElement('m:sty');sty.set(qn('m:val'),'p');prop.append(sty);r.append(prop)
            t=OxmlElement('m:t');t.text=value;r.append(t);return r
        def container(tag,items):
            node=OxmlElement('m:'+tag)
            if not isinstance(items,list):items=[items]
            for x in items:node.append(atom(x) if isinstance(x,str) else x)
            return node
        def sub(base,index):
            node=OxmlElement('m:sSub');node.append(container('e',base));node.append(container('sub',index));return node
        def fraction(num,den):
            node=OxmlElement('m:f');node.append(container('num',num));node.append(container('den',den));return node
        def tilde(base):
            node=OxmlElement('m:acc');prop=OxmlElement('m:accPr');char=OxmlElement('m:chr');char.set(qn('m:val'),'̃');prop.append(char);node.append(prop);node.append(container('e',base));return node
        def product(index,top,items):
            node=OxmlElement('m:nary');prop=OxmlElement('m:naryPr');char=OxmlElement('m:chr');char.set(qn('m:val'),'∏');prop.append(char)
            loc=OxmlElement('m:limLoc');loc.set(qn('m:val'),'undOvr');prop.append(loc);node.append(prop)
            node.append(container('sub',index));node.append(container('sup',top));node.append(container('e',items));return node
        expressions={
            1: [atom('P(',True),sub('x','1:T'),', ',sub('y','1:T'),') = ',sub('π',sub('x','1')),sub('b',sub('x','1')),'(',sub('y','1'),') ',product('k=2','T',[sub('a',[sub('x','k−1'),',',sub('x','k')]),sub('b',sub('x','k')),'(',sub('y','k'),')'])],
            2: [sub(tilde('f'),'t'),'(j) = ',sub('b','j'),'(',sub('y','t'),') ',sub('∑','i'),sub('f','t−1'),'(i) ',sub('a','ij')],
            3: [sub('f','t'),'(j) = ',fraction([sub(tilde('f'),'t'),'(j)'],sub('c','t'))],
            4: [sub('d','t'),'(j) = ',atom('log ',True),sub('b','j'),'(',sub('y','t'),') + ',sub(atom('max',True),'i'),'[',sub('d','t−1'),'(i) + ',atom('log ',True),sub('a','ij'),']'],
            5: [atom('Accuracy = ',True),fraction(atom('matching labels',True),atom('evaluated timestamps',True))],
            6: [sub(atom('F1',True),'s'),' = ',fraction(['2 ',sub('P','s'),sub('R','s')],[sub('P','s'),' + ',sub('R','s')])],
        }
        math_node=OxmlElement('m:oMath')
        for item in expressions[equation_number]:math_node.append(atom(item) if isinstance(item,str) else item)
        paragraph._p.append(math_node)
        paragraph.add_run('\t('+str(equation_number)+')')
    def code(lines):
        for line in lines:
            paragraph=d.add_paragraph(line,'Code');paragraph.paragraph_format.keep_with_next=True
        d.paragraphs[-1].paragraph_format.keep_with_next=False
    front=template_section(1)
    h=d.add_paragraph('Abstract','Front Heading')
    p('This project estimates hidden campus crowd states from noisy categorical sensor readings using a discrete Hidden Markov Model. The final product combines from-scratch Forward filtering and log-space Viterbi decoding with scaled Backward messages, posterior smoothing, and an offline Streamlit dashboard. Its user flow supports timed playback, confidence bars, belief histories, evaluation overlays, and validated CSV import and export. Evaluation uses three original 200-step sequences at noise mixing weights of 5%, 15%, and 30%, all four required scenario fixtures, and 100 additional paired random seeds. On the required seed-42 sequence at 30% noise weight, Viterbi reaches 66.50% accuracy, below the 69.00% observation baseline. Across 100 additional seeds, the corresponding means are 71.99% and 70.33%; the paired gain is 1.66 percentage points with a 95% bootstrap interval of 0.93 to 2.40 points. Eighty-five automated tests verify mathematical correctness, input handling, and dashboard integration. Browser checks confirm that playback advances and pauses. The main limitations are fixed model parameters, known noise in the primary experiment, and weak recovery of brief HIGH events. All traces are synthetic and do not establish real-campus reliability.')
    p('Keywords: Hidden Markov Model; Forward filtering; Viterbi decoding; synthetic sensor data; Streamlit')
    d.add_page_break()
    d.add_paragraph('Table of Contents','Front Heading')
    toc_anchor=d.add_paragraph('TOC_ANCHOR')

    section=template_section(2)
    replace_text(section.header._element,'[PREFIX]',prefix)

    # Main body page 1 of 15.
    page();heading('1  Introduction and Problem Definition');heading('1.1  Context and Motivation',2)
    p('A shared campus corridor can shift between nearly empty, moderate, and crowded conditions as classes change. A noisy sensor may confuse a short burst of movement with a lasting increase in occupancy. A useful monitoring interface therefore needs to show uncertainty and recent history, rather than present every reading as an unquestioned fact. This project studies that reasoning problem using the fictional FIT HANU setting and synthetic data provided by the course [1]. It does not observe students, process camera footage, or claim a measured operational benefit on campus.')
    p('The intended user is a student or instructor exploring how temporal probabilistic reasoning behaves under imperfect observations. The user can select a controlled stream, inspect current beliefs, compare decisions with hidden synthetic labels, and expose failure cases. The final application makes the inference process inspectable while preserving an offline, reproducible workflow.')
    heading('1.2  Problem Statement',2)
    p('At each discrete step, the sensor reports LOW, MEDIUM, or HIGH. The true state uses the same alphabet but remains hidden from inference. Table 1 specifies the interface between the data, AI core, and product. Synthetic truth is available only for evaluation after predictions have been produced.')
    table(['Item','Description'],[
        ('Input','Ordered observation labels and a validated HMM configuration. Optional CSV step values identify timestamps.'),
        ('Output','Normalized filtered beliefs, current marginal label, and the most likely joint path for the received prefix.'),
        ('Constraints','Python 3.11, local execution, original starter layout, no third-party HMM solver or hosted AI API.'),
        ('Assumptions','Fixed initial/transition probabilities and conditionally independent sensor emissions given the hidden state.')
    ],[3,13],'Problem specification.')

    # Main body page 2.
    page();heading('1.3  Objectives and Contributions',2)
    p('The first objective is exact inference that can be explained and checked independently. Forward returns a posterior distribution at every received timestamp. Viterbi returns one globally optimal path with a joint log score. The implementation handles zero probabilities and long streams without multiplying an entire sequence of tiny probabilities. Backward messages and smoothing extend the explanation of retrospective inference; they do not substitute for either graded algorithm.')
    p('The second objective is a usable final product around that core. The dashboard supplies Play/Pause, Reset, seeking, speed control, probability bars, an evolving state timeline, and a persistent synthetic-data notice. Evaluation mode makes truth and error metrics visible when labels exist. Observation-only uploads remain usable without claiming an accuracy that cannot be computed.')
    p('The third objective is reproducible and balanced evaluation. The mandatory experiment holds the hidden trajectory fixed across three noise regimes. An additional 100-seed experiment estimates average behavior and uncertainty. All four provided fixtures are executed exactly, while constructed stress cases isolate short spikes and sustained sensor bias. Unfavorable results are retained alongside improvements.')
    p('The final objective is a reviewable handoff: a clean code tree, pinned dependencies, executable experiments, exported predictions, a Word report, and transparent contribution and AI-assistance records. The product contribution is integration and visibility. Numerical gains from optional smoothing are attributed to the different estimator and its information budget, rather than to the interface.')
    p('Acceptance is checkable. The core must match exhaustive enumeration on short sequences; every belief row must sum to one; labels must remain independent of the evaluation truth; all original CSV files must regenerate byte for byte; each required fixture must load; malformed input must produce a clear message; and playback must advance while playing and remain stable while paused. These checks connect each stated objective to evidence rather than to a general claim of completeness.')

    # Main body page 3.
    page();heading('2  AI Background and Formal Formulation');heading('2.1  Formal Problem Formulation',2)
    p('Table 2 defines the hidden states X, observations Y, and model notation. States follow the order LOW, MEDIUM, HIGH. Each probability distribution has finite, nonnegative entries summing to one. First-order transitions and conditionally independent emissions give Equation (1) [2].')
    table(['Symbol','Meaning'],[('T, N','Number of observations and number of hidden states (N = 3).'),('Xₜ, Yₜ','Hidden state and observation at time t.'),('πⱼ','P(X₁ = j), the initial state distribution.'),('aᵢⱼ','P(Xₜ = j | Xₜ₋₁ = i), transition probability.'),('bⱼ(y)','P(Yₜ = y | Xₜ = j), emission probability.'),('fₜ(j), cₜ','Filtered belief and its positive normalization factor.'),('dₜ(j), ψₜ(j)','Best joint log score and predecessor backpointer.')],[3.6,12.4],'HMM notation.')
    equation('P(x₁:T, y₁:T) = πₓ₁ bₓ₁(y₁) ∏ₖ₌₂ᵀ aₓₖ₋₁,ₓₖ bₓₖ(yₖ)')
    p('The initial distribution is (0.50, 0.35, 0.15). Table 3 preserves the provided model values. Transition rows identify the source state; destination states occupy columns. The base emission matrix is already imperfect at noise weight zero [1].')
    table(['State','A: LOW','A: MED','A: HIGH','B₀: LOW','B₀: MED','B₀: HIGH'],[
        ('LOW','.75','.20','.05','.90','.08','.02'),('MEDIUM','.20','.60','.20','.10','.80','.10'),('HIGH','.05','.25','.70','.02','.08','.90')
    ],[2.7,2.2,2.2,2.2,2.3,2.2,2.2],'Transition and base emission matrices.')
    p('Emissions follow Bη = (1 − η)B₀ + ηU, where U has entries 1/3. The weight η is different from the wrong-reading rate. At η = 0.30, a LOW state emits LOW with probability 0.73, implying error 0.27. Overall error also depends on state frequencies.')

    # Main body page 4.
    page();heading('2.2  Selected Method',2)
    p('Forward filtering maintains fₜ(j) = P(Xₜ = j | y₁:ₜ). At the first observation, it multiplies the initial probability by the corresponding emission. At later steps, it predicts using the previous belief and A, then conditions on the new observation. Equation (2) defines the unnormalized update, and Equation (3) normalizes it. This recurrence follows directly by summing the previous hidden state in the joint factorization.')
    equation('f̃₁(j) = πⱼ bⱼ(y₁);   f̃ₜ(j) = bⱼ(yₜ) ∑ᵢ fₜ₋₁(i) aᵢⱼ')
    equation('fₜ(j) = ',('f̃ₜ(j)','cₜ'));p('Here cₜ = ∑ⱼ f̃ₜ(j). The observation log-likelihood equals ∑ₜ log(cₜ). Normalizing each step preserves relative state probabilities while avoiding a full product of small sequence probabilities.')
    p('A small worked example uses η = 0.15 and one LOW observation. The adjusted emission probabilities for LOW are 0.815, 0.135, and 0.067 from the respective hidden states. Multiplying by the initial distribution gives 0.40750, 0.04725, and 0.01005. Their sum is 0.46480. The resulting beliefs are approximately 0.876721, 0.101657, and 0.021622. Their sum is one, and the current marginal prediction is LOW. These values can be reproduced by calling forward(["LOW"], with_noise(config, 0.15)).')
    p('The filtered classifier selects the state with the largest belief. This is a causal decision: its row at time t remains unchanged if later observations are appended. The confidence bars display the entire distribution so that a narrow lead over another state remains visible. Maximum posterior mass is a model belief, not a guaranteed probability of correct real-world operation.')
    p('A robust implementation checks cₜ before dividing. If every compatible hidden path gives the evidence zero probability, the conditional posterior is undefined. The core raises a descriptive error instead of inventing a uniform distribution. The supplied default model has positive emissions, but this policy matters when checking custom or deliberately degenerate models.')

    # Main body page 5.
    page();p('Viterbi uses a maximum in place of Forward\'s sum and stores the best predecessor for each state. In log space, Equation (4) updates the best joint score. Initialization uses log(πⱼ) + log(bⱼ(y₁)). Backtracking from the best final state reconstructs one path; ties use the configured state order [3].')
    equation('dₜ(j) = log bⱼ(yₜ) + maxᵢ {dₜ₋₁(i) + log aᵢⱼ}')
    p('The returned score is log P(x*, y), not P(Xₜ | y₁:ₜ), a confidence percentage, or the total observation evidence. The README requires a joint log score, whereas the original stub describes a probability. The implementation follows the README and offers a separate viterbi_probability wrapper. That wrapper may underflow, while the log score remains usable.')
    p('Backward starts with a terminal message of one and recurses from the end. Its scaled messages need not sum to one. Multiplying Forward beliefs by those messages and normalizing gives smoothed marginals P(Xₜ | y₁:ₖ). In the full-sequence setting the conditioning endpoint is T; in the dashboard it is the received prefix endpoint k. Consequently, an earlier timestamp can be revised using later readings already received. The last smoothed marginal equals the current filtered marginal.')
    heading('2.3  Baseline and Related Work',2)
    p('The primary baseline predicts the observation label itself. It uses the same sensor alphabet without temporal context and needs no fitted parameters. A secondary baseline always predicts LOW because LOW has the highest supplied initial probability. Neither baseline selects its rule from the evaluation labels. For an online comparison, these baselines and Forward use only data available at each timestamp.')
    p('Forward–Backward inference and Viterbi are established dynamic-programming methods [2], [3]. Their roles differ: filtering estimates the current marginal, smoothing estimates marginal states with later evidence, and Viterbi chooses one joint trajectory. This project implements those operations directly instead of importing an HMM solver. It keeps the supplied parameters fixed; parameter learning, neural models, and duration-aware extensions are outside the implemented method. They are possible future work rather than unmeasured competitors.')

    # Main body page 6.
    page();heading('3  System Architecture and Algorithm Design');heading('3.1  User Flow',2)
    p('The user begins by selecting a committed benchmark, a required scenario, an additional stress case, or a CSV upload. The application validates the selected data, applies the selected noise weight to the emissions, and starts at the first row. Figure 1 shows the actual browser view before playback. Its left sidebar contains the data choice and controls; the main area displays the received observation and current beliefs.')
    picture('ui_filtering_mono.png',15.6,'Initial dashboard. Left: stream and playback controls. Centre: received prefix and filtered state. Right: uncertainty and state timeline. Grayscale reproduction of the application.')
    p('The step slider seeks within the selected sequence. Play advances it using timed Streamlit fragments, while Pause stops progression [4]. Changing the data source or noise setting resets the cursor. Reset returns to the beginning. The top warning remains visible independently of evaluation mode, making the synthetic origin part of the main user flow.')

    # Main body page 7.
    page();p('After inspecting beliefs, the user can enable Evaluation mode. Figure 2 shows the resulting comparison on the received prefix. The ground-truth overlay and metrics help explain disagreements; they do not become inputs to the AI core. The plotted path may change retrospectively because prefix Viterbi can revise its earlier labels as new evidence arrives.')
    picture('ui_evaluation_mono.png',15.6,'Evaluation view on the received prefix. The timeline adds synthetic truth, and the comparison table reports accuracy and macro F1. Grayscale reproduction of the application.')
    p('A CSV containing only an observation column supports inference but disables evaluation. Optional step values must be nonnegative and strictly increasing. If a hidden_state column is present, every row must contain a valid state. The upload limit is 2 MB and 10,000 rows. Errors appear as readable messages. Exported predictions contain only the received prefix; truth is omitted when Evaluation mode is off. The user can therefore inspect an unlabeled stream without receiving an invented performance score.')

    # Main body page 8.
    page();heading('3.2  System Overview',2)
    p('Figure 3 separates infrastructure, inference, presentation, and evaluation. The key boundary is the observation-only interface into traffic_core.py. Synthetic truth enters the metric stage through a separate branch, after decoding. This makes it possible to test explicitly that evaluation labels cannot improve predictions.')
    picture('architecture.png',12.2,'System data flow. Solid arrows carry configuration, observations, or predictions. The dashed truth branch enters evaluation only.')
    p('loader.py reads JSON and CSV, checks the input schema, and provides the exact scenario fixtures. with_noise returns a separate configuration with adjusted emissions, leaving the original unchanged. traffic_core.py validates probability tables and implements the dynamic programming passes using the standard library. evaluation.py computes matching accuracy, per-class scores, confusion matrices, transition errors, and probabilistic diagnostics.')
    p('app.py manages the selected stream, cursor, playback state, and presentation. Its inference calls receive a list extracted from sequence[:cursor + 1]. Optional smoothing follows the same boundary. Streamlit reruns the timed fragment rather than using a blocking loop [4]. Cache entries are bounded to limit retained prefix results. experiment.py is a separate batch entry point that writes complete predictions and numeric evidence without requiring the interface.')

    # Main body page 9.
    page();heading('3.3  Algorithm Design',2)
    p('Algorithm 1 summarizes the two required passes. Each target state considers every predecessor, giving O(TN²) time. Belief histories and backpointers require O(TN) storage. A filter that emits each result immediately can keep only O(N) internal state, but this dashboard retains history for visual inspection.')
    code(['Algorithm 1: Filtering and optimal path decoding','Input: observations y[1:T], validated model (pi, A, B)','Output: beliefs[1:T], best_path, best_joint_log_score','1. f <- normalize(pi * B[:, y[1]]); beliefs <- [f]','2. d <- log(pi) + log(B[:, y[1]])','3. for t = 2 ... T:','4.   f_new[j] <- B[j,y[t]] * sum_i(f[i] * A[i,j])','5.   f <- normalize(f_new); append f to beliefs','6.   d_new[j] <- log(B[j,y[t]]) + max_i(d[i]+log(A[i,j]))','7.   psi[t,j] <- first maximizing predecessor i','8.   d <- d_new','9. choose best final state and follow psi backwards','10. return beliefs, reconstructed path, best final d'])
    heading('3.4  Implementation and Design Decisions',2)
    p('Table 4 records the main decisions. Python 3.11 supplies the inference runtime. Streamlit provides the local interface [4], NumPy supports repeated-run summaries [5], pandas formats tables [6], Matplotlib exports figures [7], Altair renders interactive charts [8], PyArrow transfers tabular UI data [9], and pytest runs automated checks [10]. None performs the HMM inference on behalf of the core.')
    table(['Decision','Alternative','Reason'],[('Scale Forward; log Viterbi','Multiply full joint probabilities','Avoid long-sequence numerical underflow.'),('Separate truth from inference','Pass full labeled CSV rows to core','Prevent accidental evaluation leakage.'),('Recompute received prefix','Maintain an incremental decoder','Keep demonstration boundaries simple and inspectable.'),('Validate before decoding','Silently repair invalid probabilities','Expose malformed or impossible inputs.')],[4.1,5.2,6.7],'Key design decisions.')

    # Main body page 10.
    page();heading('4  Experimental Methodology and Results');heading('4.1  Experimental Setup',2)
    p('The primary evaluation uses the original three CSV files, each with T = 200 and seed 42. The generator consumes a fixed number of draws per step, so the hidden trajectory stays identical across η = 0.05, 0.15, and 0.30. This equality is tested rather than assumed. Decoders receive the corresponding adjusted emissions, with fixed A and π. The primary protocol therefore assumes known generating noise; it is not an estimate of unknown sensor quality.')
    p('The extended protocol uses seeds 1000–1099 at each of the same three weights: 300 additional sequences and 60,000 synthetic timestamps. Each seed pairs the same hidden trajectory across noise conditions. Method summaries treat the sequence as the unit of replication. We bootstrap whole sequences 2,000 times using seed 20261128; paired gains resample per-seed accuracy differences. No train/test split is needed because no model parameter is learned from these labels.')
    p('The experiment ran under Python 3.11.18 on a Linux x86-64 execution environment. The primary versions are Streamlit 1.39.0, NumPy 1.26.4, pandas 2.2.3, Matplotlib 3.9.2, Altair 5.4.1, PyArrow 17.0.0, and pytest 8.3.3. Hardware-specific timings are diagnostics rather than controlled latency benchmarks. The complete dependency set is pinned in requirements-lock.txt.')
    p('The exact fixture inputs, metric tables, and prediction files are written by the following commands, run inside code/. Final experiment tables derive from those outputs. The Midterm comparison row reproduces the supplied presentation, slide 14 [11].')
    code(['python -m pip install -r requirements-lock.txt','python experiment.py --seeds 100','python -m pytest tests -q','python scripts/verify_data.py'])
    p('Correctness checks include exhaustive enumeration of all short hidden paths, 20 random model comparisons, zero probabilities, impossible evidence, deterministic ties, and a 12,000-observation stream. Input and Streamlit integration checks bring the suite to 85 passing tests. A separate browser check observed progression from 1/200 to 4/200 and verified that the paused value stayed at 4/200. This is a functional smoke test, not a measured usability study.')

    # Main body page 11.
    page();heading('4.2  Evaluation Metrics',2)
    p('Accuracy is the fraction of timestamps whose predicted label matches synthetic truth, as defined in Equation (5). It is easy to interpret but can conceal errors in a rare class. Macro F1 averages the three class-specific F1 values; Pₛ and Rₛ denote precision and recall in Equation (6). Undefined precision, recall, or F1 receives zero, including a class absent from a short fixture. Confusion matrices use true rows and predicted columns.')
    equation('Accuracy = ',('number of matching state labels','number of evaluated timestamps'))
    equation('F1ₛ = 2 precisionₛ recallₛ / (precisionₛ + recallₛ)')
    p('Transition-step accuracy restricts evaluation to timestamps whose true state differs from the preceding step. This exposes the cost of temporal persistence. Forward log loss averages −log probability assigned to truth. Brier score averages the sum of squared errors against one-hot truth. Neither establishes real-world calibration. Repeated-run standard deviations describe sequence variability, while bootstrap intervals describe uncertainty of a synthetic mean.')
    heading('4.3  Results',2)
    p('Table 5 compares reported Midterm scores [11] with the final seed-42 rerun. Viterbi matches the reported 82.00%, 75.50%, and 66.50%. As noise increases, observations lose 13.5 percentage points, Forward 12.5, and Viterbi 15.5. At the highest weight, Viterbi trails observations by 2.5 points. Optimal joint decoding does not guarantee the best per-timestamp accuracy.')
    mandatory=[('Observation baseline',*[f"{100*results['committed'][str(n)]['metrics']['Observation']['accuracy']:.2f}" for n in [.05,.15,.30]])]
    mandatory.append(('Midterm Viterbi [11]',*[f"{100*midterm['reported_viterbi_accuracy'][str(n)]:.2f}" for n in [.05,.15,.30]]))
    for method,label in [('Forward','Final Forward'),('Viterbi','Final Viterbi'),('Smoothed','Final smoothing')]:
        mandatory.append((label,*[f"{100*results['committed'][str(n)]['metrics'][method]['accuracy']:.2f}" for n in [.05,.15,.30]]))
    table(['Method','η = 5%','η = 15%','η = 30%'],mandatory,[6.1,3.3,3.3,3.3],'Reported Midterm accuracy and final seed-42 rerun (%).')

    # Main body page 12.
    page();p('Table 6 evaluates the final estimators on 100 additional seeds. Each entry is mean accuracy ± sample standard deviation in percentage points. The Midterm presentation did not report this repeated-seed experiment, so these values are not assigned to the historical Midterm implementation. Smoothing is an optional extension with a different information budget.')
    repeated=[]
    for method,label in [('Observation','Observation baseline'),('Forward','Final Forward'),('Viterbi','Final Viterbi'),('Smoothed','Final smoothing')]:
        entries=[]
        for noise in [.05,.15,.30]:
            values=[100*float(x['accuracy']) for x in runs if x['method']==method and float(x['noise_weight'])==noise]
            entries.append(f'{statistics.mean(values):.2f} ± {statistics.stdev(values):.2f}')
        repeated.append((label,*entries))
    table(['Method','η = 5%','η = 15%','η = 30%'],repeated,[6.4,3.2,3.2,3.2],'Repeated evaluation: mean ± sample standard deviation over 100 sequences per condition.')
    picture('multiseed_monochrome.png',14.0,'Repeated-seed mean accuracy with 95% bootstrap intervals. Line patterns distinguish methods in monochrome.')
    heading('4.4  Discussion',2)
    p('At η = 0.30, mean Viterbi accuracy is 71.99%, compared with 70.33% for observations. Its mean paired gain is 1.66 points, with a 95% bootstrap interval of 0.93–2.40 points. Smoothing gains 2.68 points, with interval 2.15–3.18. These estimates describe the supplied generator. At η = 0.05, the Viterbi change is −0.12 points with interval −0.55–0.31, so a clear improvement is not established. The original seed-42 failure and the repeated-seed improvement answer different questions and both remain part of the evidence.')

    # Main body page 13.
    page();heading('5  Scenario Evaluation and Failure Analysis');heading('5.1  Scenario Results',2)
    p('Table 7 executes the four supplied fixtures using their exact lengths, seeds, and noise settings. Additional constructed trajectories isolate failure mechanisms and are labeled CUSTOM in the interface. Loading and decoding are operationally successful for every case, but that does not turn an incorrect prediction into an accuracy success. The table reports the observed Viterbi outcome separately.')
    scenario_rows=[]
    for name,short in [('P06-STABLE-LOW','Stable LOW'),('P06-RAPID-TRANSITION','Rapid transition'),('P06-HIGH-NOISE','High noise'),('P06-MISLEADING-OBSERVATIONS','Misleading observations')]:
        x=results['scenarios'][name]
        scenario_rows.append((short,str(x['length']),f"{100*x['metrics']['Observation']['accuracy']:.2f}%",f"{100*x['metrics']['Viterbi']['accuracy']:.2f}%"))
    for name,short in [('CUSTOM-STATIONARY-LOW','CUSTOM stationary LOW'),('CUSTOM-BRIEF-SPIKES','CUSTOM brief spikes'),('CUSTOM-SUSTAINED-SENSOR-BIAS','CUSTOM sensor bias')]:
        x=results['supplementary_stress'][name]
        scenario_rows.append((short,str(x['length']),f"{100*x['metrics']['Observation']['accuracy']:.2f}%",f"{100*x['metrics']['Viterbi']['accuracy']:.2f}%"))
    table(['Scenario','Steps','Observation','Viterbi'],scenario_rows,[7.0,1.8,3.6,3.6],'Required fixtures and additional stress results.')
    p('The stable fixture contains 39 LOW timestamps out of 40, so it represents its stated behavior. The rapid fixture contains 14 true switches in 50 steps. The misleading fixture does not demonstrate an accuracy gain for Viterbi. In the constructed brief-spike case, Figure 5 reveals why an apparently strong total score can hide missed HIGH events.')
    picture('brief_spikes_monochrome.png',14.4,'Constructed short spikes. Viterbi recovers two of the five HIGH timestamps, giving HIGH recall of 40% despite 87.80% overall accuracy.')

    # Main body page 14.
    page();heading('5.2  Failure Analysis',2)
    p('Brief events: at steps 26–28 of CUSTOM-BRIEF-SPIKES, truth is HIGH while observations are HIGH, LOW, MEDIUM. Viterbi selects LOW throughout that block. Across both bursts it recovers only two of five HIGH timestamps. The cause is the combined transition penalty and weak or contradictory emissions during a short duration. A duration-aware model or a decision threshold chosen for HIGH-event recall could help, but neither change has been validated here.')
    p('Sustained sensor bias: CUSTOM-SUSTAINED-SENSOR-BIAS keeps truth HIGH for 60 steps and forces LOW observations at steps 20–39. The model follows the contradictory block, giving 66.67% Viterbi accuracy overall. This is an emission-model mismatch rather than a numerical failure. A sensor-health state or a second independent sensor could supply evidence needed to distinguish a fault from a real crowd change.')
    p('Frequent transitions: on the original high-noise trace, Viterbi reaches only 54.17% accuracy at true transition timestamps, compared with 65.28% for Forward and 68.06% for observations. Persistence can remove an erroneous isolated reading, but it can also suppress a genuine change. The appropriate choice depends on the cost of a missed event. Higher noise alone does not invalidate the simulator\'s hidden first-order process.')
    heading('5.3  Improvement over the Midterm',2)
    p('The supplied Midterm deck documents normalized Forward filtering, log-space Viterbi, validation, accuracy, and three noise levels [11]. Its reported Viterbi scores match the final rerun in Table 5. Table 8 compares documented Midterm capabilities with the verified final product. The interface is not credited with an accuracy gain; repeated-seed evaluation and optional smoothing are reported separately.')
    table(['Area','Midterm documentation','Final product'],[('Interaction','Algorithms and live demonstration.','Timed playback, seeking, and reset.'),('Interpretation','Forward distributions; Viterbi path.','Posterior bars, beliefs, and truth overlay.'),('Input handling','HMM input validation.','Validated CSV and unlabeled streams.'),('Evidence','Three noise levels; Viterbi scores.','Four fixtures, constructed stress, and repeated seeds.')],[3.4,5.6,7.0],'Documented Midterm capabilities and verified final features.')

    # Main body page 15.
    page();heading('6  Limitations, Ethics and Conclusion');heading('6.1  Limitations and Future Work',2)
    p('The parameters are supplied and fixed. The primary experiment knows the generating noise weight, and the data are synthetic. These conditions limit any claim of generalization. A homogeneous first-order transition model cannot explicitly represent class schedules, how long a crowd has persisted, or correlated group arrivals. Independent emissions also miss persistent sensor faults. Additional noise reduces evidence quality while leaving the simulator\'s hidden transition law intact.')
    p('Prefix recomputation gives O(T²N²) cumulative playback work, limiting long streams. Next steps are to define event costs, collect appropriately consented real data, assess calibration and duration effects, and implement incremental filtering or bounded-lag decoding.')
    heading('6.2  Ethical Considerations',2)
    p('No personal records, faces, or live sensor feeds are used. The product runs locally and displays a persistent synthetic-data notice. Ground truth remains outside inference, and evaluation results preserve failures instead of selecting only favorable seeds. A real deployment would need data minimization, access control, and consent review. Model labels must not automatically trigger consequential decisions about identifiable students.')
    p('Over-trust is a practical risk. A maximum posterior can look precise even when the model is wrong. The interface therefore exposes all state beliefs, raw observations, and failure examples. A rare HIGH state can matter more than the dominant LOW state, so class-specific recall must accompany total accuracy when assessing event detection. The AI-assistance record in Appendix C makes the development process transparent.')
    heading('6.3  Conclusion',2)
    p('The final product combines exact HMM inference with an inspectable local user flow and reproducible evaluation. The required high-noise seed-42 result is unfavorable to Viterbi, while 100 additional seeds show a modest mean gain of 1.66 percentage points over observations. The same model can miss brief important events. Mathematical correctness, product usability, and real-world reliability are therefore distinct questions; this project establishes the first and demonstrates the second within a synthetic educational setting.')

    # Front matter does not count toward the 15-page body; subsequent material is excluded too.
    page();heading('References')
    refs=[
        '[1] vinhnt21, “Project 06: Campus Crowd State Estimator,” ain-projects, GitHub, commit 3ce4b438e9e1de0e887aa49f969376860ee422c3. [Online]. Available: https://github.com/vinhnt21/ain-projects/tree/main/project-06-hmm-traffic (accessed Nov. 28, 2026).',
        '[2] L. R. Rabiner, “A tutorial on hidden Markov models and selected applications in speech recognition,” Proceedings of the IEEE, vol. 77, no. 2, pp. 257–286, 1989, doi: 10.1109/5.18626.',
        '[3] A. J. Viterbi, “Error bounds for convolutional codes and an asymptotically optimum decoding algorithm,” IEEE Transactions on Information Theory, vol. 13, no. 2, pp. 260–269, 1967, doi: 10.1109/TIT.1967.1054010.',
        '[4] Streamlit, “st.fragment,” Streamlit documentation, version 1.39.0. [Online]. Available: https://docs.streamlit.io/1.39.0/develop/api-reference/execution-flow/st.fragment (accessed Nov. 28, 2026).',
        '[5] NumPy Developers, “NumPy documentation,” version 1.26. [Online]. Available: https://numpy.org/doc/1.26/ (accessed Nov. 28, 2026).',
        '[6] The pandas Development Team, “pandas documentation,” version 2.2.3, 2024. [Online]. Available: https://pandas.pydata.org/pandas-docs/version/2.2.3/ (accessed Nov. 28, 2026).',
        '[7] Matplotlib Development Team, “Matplotlib documentation,” version 3.9.2. [Online]. Available: https://matplotlib.org/3.9.2/ (accessed Nov. 28, 2026).',
        '[8] Vega-Altair Developers, “Vega-Altair documentation.” [Online]. Available: https://altair-viz.github.io/ (accessed Nov. 28, 2026).',
        '[9] Apache Arrow Developers, “PyArrow,” Apache Arrow Python documentation. [Online]. Available: https://arrow.apache.org/docs/python/ (accessed Nov. 28, 2026).',
        '[10] pytest Development Team, “pytest documentation.” [Online]. Available: https://docs.pytest.org/en/8.3.x/ (accessed Nov. 28, 2026).',
        '[11] Group G04, “Project 6: Campus Crowd State Estimator Using HMM,” Midterm presentation, Artificial Intelligence, Hanoi University, 2026, slide 14, supplied file PRJ_06.pdf.'
    ]
    for ref in refs:p(ref,'Reference')
    page();heading('Appendix A  Reproducibility')
    p('Run commands from code/, where requirements.txt, starter/, data/, and experiment.py are located. The full experiment produces the mandatory comparison, four fixtures, repeated-seed statistics, bootstrap intervals, mismatch grid, prediction CSVs, and scientific figures. No hosted inference service is needed.')
    code(['python3.11 -m venv .venv','source .venv/bin/activate','python -m pip install -r requirements-lock.txt','python experiment.py --seeds 100','python -m pytest tests -q','python scripts/verify_data.py','python -m streamlit run starter/app.py'])
    p('Windows PowerShell can use .\\.venv\\Scripts\\python.exe directly after creating the environment with py -3.11 -m venv .venv. This avoids changing execution policy. The README gives the corresponding commands.')
    p('Final results in Tables 5–7 derive from results/results.json and results/multiseed_runs.csv. The Midterm row is recorded in results/midterm_evidence.json from the supplied slide 14 [11]. Table 6 uses the sample standard deviation with n−1 in the denominator. The 95% intervals use 2,000 whole-sequence bootstrap resamples. Figures 4–5 are rebuilt by the following commands. Application screenshots show actual browser execution and are included as report assets, while architecture.dot records the exact component diagram.')
    code(['python scripts/render_final_report_figures.py','python -m pip install -r requirements-report.txt','python scripts/build_final_report.py'])
    p('The original SHA256SUMS has stale entries for the two original JSON files. The three CSV hashes match. Original bytes are preserved, SHA256SUMS.verified records the actual input digests, and results/upstream_checksum_audit.json records both expected and actual values. The verifier handles this known source discrepancy explicitly rather than overwriting the original manifest.')
    p('Inference input contracts: empty input returns empty tables and an empty Viterbi path with log mass zero. Accuracy rejects empty or unequal-length sequences. Invalid probabilities, unknown symbols, and impossible evidence raise ValueError. A truth-replacement test confirms that changing every evaluation label leaves posteriors and predictions unchanged.')
    page();heading('Appendix B  Member Contributions')
    p('The group-provided contribution shares sum to 100%. An asterisk identifies the group representative who submits the package.')
    contribution_rows=[]
    for m in meta['members']:
        marker='*' if m['student_id']==meta['representative_student_id'] else ''
        contribution_rows.append((m['student_id'],m['name']+marker,m['tasks'],str(m['contribution_percent'])))
    table(['Student ID','Full name','Main tasks','%'],contribution_rows,[3.4,6.0,5.0,1.6],'Member contributions supplied by the group.')
    heading('Appendix C  Use of Generative AI Tools')
    p('ChatGPT/Codex assisted with algorithm implementation, test construction, experiment scripts, product integration, technical explanations, and report drafting. The numerical evidence comes from the executable experiments and tests, including unfavorable outcomes. AI assistance does not replace the named authors\' responsibility for checking the submission, understanding the methods, and defending its claims.')
    table(['Tool','Purpose','Files or sections affected'],[('ChatGPT / Codex','Code assistance, debugging, test and report drafting.','starter/, experiment.py, scripts/, tests/, and report text.')],[3.2,6.2,6.6],'Generative AI assistance.')

    # Populate an editable TOC with actual cached page numbers and internal links.
    from docx.text.paragraph import Paragraph
    toc_paragraphs=[]
    for name,level,number,bookmark in headings:
        node=OxmlElement('w:p');toc_anchor._p.addprevious(node);paragraph=Paragraph(node,toc_anchor._parent)
        paragraph.paragraph_format.line_spacing=1.0;paragraph.paragraph_format.space_after=Pt(1)
        paragraph.paragraph_format.left_indent=Cm(.45 if level==2 else 0)
        paragraph.paragraph_format.tab_stops.add_tab_stop(Cm(16-(.45 if level==2 else 0)),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
        hyperlink=OxmlElement('w:hyperlink');hyperlink.set(qn('w:anchor'),bookmark)
        run=OxmlElement('w:r');rpr=OxmlElement('w:rPr');size=OxmlElement('w:sz');size.set(qn('w:val'),'24');rpr.append(size);run.append(rpr)
        text=OxmlElement('w:t');text.text=name;run.append(text);hyperlink.append(run);paragraph._p.append(hyperlink)
        paragraph.add_run('\t'+str(number)).font.size=Pt(12)
        toc_paragraphs.append(paragraph)
    toc_begin=OxmlElement('w:r');toc_begin_field=OxmlElement('w:fldChar');toc_begin_field.set(qn('w:fldCharType'),'begin');toc_begin.append(toc_begin_field)
    toc_instr_run=OxmlElement('w:r');toc_instr=OxmlElement('w:instrText');toc_instr.text=' TOC '+chr(92)+'o '+chr(34)+'1-2'+chr(34)+' '+chr(92)+'h '+chr(92)+'z '+chr(92)+'u ';toc_instr_run.append(toc_instr)
    toc_separator_run=OxmlElement('w:r');toc_separator=OxmlElement('w:fldChar');toc_separator.set(qn('w:fldCharType'),'separate');toc_separator_run.append(toc_separator)
    first=toc_paragraphs[0]._p
    first.insert(0,toc_begin);first.insert(1,toc_instr_run);first.insert(2,toc_separator_run)
    toc_end=OxmlElement('w:r');toc_end_field=OxmlElement('w:fldChar');toc_end_field.set(qn('w:fldCharType'),'end');toc_end.append(toc_end_field);toc_paragraphs[-1]._p.append(toc_end)
    toc_anchor._element.getparent().remove(toc_anchor._element)
    # No guidance text or placeholder instructions from the original template remain.
    output.parent.mkdir(parents=True,exist_ok=True)
    d.core_properties.title='Campus Crowd State Estimator Final Report'
    d.core_properties.author='; '.join(x['name'] for x in meta['members'])
    d.core_properties.subject='Artificial Intelligence Project 06 Final Report'
    for section in d.sections:
        for reference in list(section._sectPr):
            if reference.tag in {qn('w:headerReference'),qn('w:footerReference')} and reference.get(qn('w:type')) != 'default':
                section._sectPr.remove(reference)
    for flag in d.settings.element.findall(qn('w:evenAndOddHeaders')):
        d.settings.element.remove(flag)
    d.save(output)
    report_audit={'prefix':prefix,'intended_main_body_pages':15,'planned_front_pages':3,'planned_total_pages':21,'headings':headings,'member_percentages':[x['contribution_percent'] for x in meta['members']],'output':output.name,'browser_validation':json.loads((ASSETS/'browser_check.json').read_text()),'template_cover_preserved':True,'template_styles_preserved':True,'template_sections_preserved':True}
    (ROOT/'results/final_report_audit.json').write_text(json.dumps(report_audit,ensure_ascii=False,indent=2)+'\n')
    print(output)


if __name__=='__main__':main()
