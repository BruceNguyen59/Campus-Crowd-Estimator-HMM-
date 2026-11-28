"""Rebuild monochrome report evidence from deterministic result files."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/final_report_assets'


def main():
    OUT.mkdir(exist_ok=True)
    data=json.loads((ROOT/'results/results.json').read_text())
    plt.rcParams.update({'font.family':'serif','font.size':10,'pdf.fonttype':42})
    styles=[('Observation','black','o','-'),('Forward','.35','s','--'),('Viterbi','.1','^','-.'),('Smoothed','.6','D',':')]
    fig,ax=plt.subplots(figsize=(6.2,3))
    for method,color,marker,line in styles:
        rows=[x for x in data['multiseed_summary'] if x['method']==method]
        xs=[100*x['noise_weight'] for x in rows]
        ys=[100*x['mean_accuracy'] for x in rows]
        lower=[100*(x['mean_accuracy']-x['ci95_low']) for x in rows]
        upper=[100*(x['ci95_high']-x['mean_accuracy']) for x in rows]
        ax.errorbar(xs,ys,yerr=[lower,upper],color=color,marker=marker,linestyle=line,capsize=3,label=method)
    ax.set(xlabel='Noise mixing weight (%)',ylabel='Mean accuracy (%)',xticks=[5,15,30])
    ax.legend(ncol=2,fontsize=8)
    ax.spines[['right','top']].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT/'multiseed_monochrome.png',dpi=220)
    plt.close(fig)
    case=data['supplementary_stress']['CUSTOM-BRIEF-SPIKES']
    from starter.loader import supplementary_stress_cases
    truth=[r['hidden_state'] for r in supplementary_stress_cases()['CUSTOM-BRIEF-SPIKES']['rows']]
    states=['LOW','MEDIUM','HIGH']
    fig,ax=plt.subplots(figsize=(6.2,2.4))
    ax.step(range(len(truth)),[states.index(s) for s in truth],where='mid',color='black',linewidth=2,label='Truth')
    ax.plot([states.index(s) for s in case['predictions']['Observation']],color='.6',linestyle=':',label='Observation')
    ax.plot([states.index(s) for s in case['predictions']['Viterbi']],color='.15',linestyle='--',label='Viterbi')
    ax.set(xlabel='Step',yticks=[0,1,2],yticklabels=states)
    ax.legend(ncol=3,fontsize=8,loc='upper right')
    ax.spines[['right','top']].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT/'brief_spikes_monochrome.png',dpi=220)
    plt.close(fig)
    for name in ['ui_filtering','ui_evaluation','ui_sensor_bias']:
        source=OUT/(name+'.png')
        if source.exists():
            with Image.open(source) as im:
                im.convert('L').save(OUT/(name+'_mono.png'))


if __name__=='__main__':
    import sys
    sys.path.insert(0,str(ROOT))
    main()
