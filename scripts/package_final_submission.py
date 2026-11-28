"""Create the instructor's exact slides/code/report layout using the ORIGINAL Midterm PDF.

Example:
python scripts/package_final_submission.py --midterm-slides /path/to/original_midterm.pdf

--allow-incomplete writes a clearly marked working package with an empty slides
folder when the original presentation has not yet been provided. It never
substitutes a newly generated deck for the historically presented slides.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
EXCLUDED_DIRS={'.git','.venv','venv','env','__pycache__','.pytest_cache','.ipynb_checkpoints','.idea','.vscode','__MACOSX','node_modules'}
EXCLUDED_SUFFIXES={'.pyc','.pyo','.log','.aux','.out','.nav','.snm','.toc','.vrb','.h5','.pt','.pkl','.ckpt'}
SCRIPTS={'__init__.py','generate_sequence.py','verify_data.py','render_final_report_figures.py','build_final_report.py','package_final_submission.py'}
TOP_FILES={'README.md','HUONG_DAN_VI.md','requirements.txt','requirements-lock.txt','requirements-report.txt','experiment.py','run.sh','run.bat','submission_metadata.json','PROVENANCE.json','.gitignore','.python-version'}


def include(path):
    rel=path.relative_to(ROOT)
    if any(part in EXCLUDED_DIRS for part in rel.parts) or path.suffix in EXCLUDED_SUFFIXES or path.name in {'.env','.DS_Store'}:
        return False
    if len(rel.parts)==1:return path.name in TOP_FILES
    if rel.parts[0] in {'starter','tests','data','results','.streamlit','.github'}:return True
    if rel.parts[0]=='scripts':return len(rel.parts)==2 and path.name in SCRIPTS
    if rel.parts[0]=='docs':
        return rel.parts[1]=='final_report_assets' or path.name in {'final_report_template.docx','VALIDATION.md','DEFENSE_QA_EN_VI.md','SUBMISSION_STATUS.md'}
    return False


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--midterm-slides',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--allow-incomplete',action='store_true')
    args=parser.parse_args()
    meta=json.loads((ROOT/'submission_metadata.json').read_text())
    prefix=f"{meta['class_code']}_G{meta['group']:02d}_P{meta['project']:02d}"
    report_dir=ROOT.parent/'report' if ROOT.name=='code' and ROOT.parent.name==prefix else ROOT/'report'
    report=report_dir/f'{prefix}_report.docx'
    if not report.is_file():parser.error('Build the Word report before packaging')
    slides=args.midterm_slides
    if slides is None and meta.get('midterm_slides_path'):slides=Path(meta['midterm_slides_path'])
    if slides is None and not args.allow_incomplete:parser.error('The exact original Midterm PDF is required; attach it or pass --midterm-slides')
    if slides and (not slides.is_file() or not slides.read_bytes().startswith(b'%PDF')):parser.error('Midterm slides must be an existing PDF')
    complete=bool(slides)
    filename=prefix+('' if complete else '_WORKING')+'.zip'
    output=args.output or ROOT.parent/'dist'/filename
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,'w',ZIP_DEFLATED,compresslevel=9) as archive:
        for folder in ['slides','code','report']:archive.writestr(f'{prefix}/{folder}/','')
        if slides:archive.write(slides,f'{prefix}/slides/{prefix}_midterm_slides.pdf')
        archive.write(report,f'{prefix}/report/{prefix}_report.docx')
        for path in sorted(ROOT.rglob('*')):
            if path.is_file() and include(path):archive.write(path,f'{prefix}/code/{path.relative_to(ROOT).as_posix()}')
    with ZipFile(output) as archive:
        assert archive.testzip() is None
        for name in archive.namelist():
            assert name.split('/')[0]==prefix
            assert not any(part in EXCLUDED_DIRS for part in Path(name).parts)
    print(output)
    print('Original Midterm PDF included' if complete else 'WORKING PACKAGE: original Midterm PDF is still missing')
    if not meta.get('github_url'):print('Group GitHub repository URL has not yet been supplied')


if __name__=='__main__':main()
