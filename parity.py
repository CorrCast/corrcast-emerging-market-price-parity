"""CorrCast Emerging Market Price Parity Index. Python 3.10+."""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

FIELDS = ['EEM open','EEM close','EUM open','EUM close']


def inputs(path):
    if not path:
        rng = np.random.default_rng(104)
        n = 3146
        gap,day,noise = rng.normal(0,[.009,.012,.001],(n,3)).T
        close = 100*((1+gap)*(1+day)).cumprod()
        inverse = 100*((1-gap)*(1-day+noise)).cumprod()
        return pd.DataFrame(dict(zip(FIELDS,[close/(1+day),close,inverse/(1-day+noise),inverse])),
                            index=pd.bdate_range('2008-01-02',periods=n)),None
    if path.lower().endswith('.csv'):
        return pd.read_csv(path,parse_dates=['Date'],index_col='Date')[FIELDS],None
    with pd.ExcelFile(path,engine='openpyxl') as file:
        cache = file.parse('CorrCast Index',usecols='A:AE',index_col=0)
        cache = cache.loc[cache.index.notna()]
        parts = [file.parse(name,usecols='A,B,E',index_col=0).reindex(cache.index)
                 for name in ['EEM Data','EUM Data']]
    prices = pd.concat(parts,axis=1)
    prices.columns = FIELDS
    return prices,cache


def replay(p):
    if len(p)<10 or p.index.has_duplicates or not p.index.is_monotonic_increasing:
        raise ValueError('At least ten unique, increasing dates required')
    if not np.isfinite(p.values).all() or p.min().min()<=0:
        raise ValueError('Supply positive prices for both ETFs on each date')
    gap = p['EEM open']/p['EEM close'].shift()-1
    day = p['EEM close']/p['EEM open']-1
    inverse = p['EUM close']/p['EUM open']-1
    short,mid,slow = [gap.rolling(n,min_periods=min(n,3)).mean() for n in [2,3,4]]
    short.iloc[:3] = np.nan
    fast = short.rolling(4,min_periods=2).std()>mid.rolling(4,min_periods=2).std()
    score = short.where(fast,slow)
    score.iloc[:4] = np.nan  # The first trading row has a blank score and selects EUM.
    signal = pd.Series(np.where(score>0,np.where(gap>slow,1,0),-1),index=p.index)
    signal.iloc[:3] = 0
    raw = day.where(signal==1,inverse.where(signal==-1,0.))
    reset = pd.Series(p.index.day,index=p.index).diff()<0
    # Original additive tracker omits the first return of each new month.
    tracker = raw.mask(reset,0.).groupby(reset.cumsum()).cumsum()
    held = signal.mask(tracker.shift() < -.05,0)
    out = pd.DataFrame({'Gap':gap,'Signal':signal,'Tracker':tracker,'Held':held,
                        'Original':raw.where(held!=0,0.),'Unfiltered':raw,
                        'Passive':p['EEM close'].pct_change().fillna(0.)})
    out.index.name = 'Date'
    # Alternative: count the first day and check the current month only.
    prior = raw.groupby(reset.cumsum()).cumsum()-raw
    out['Reset test'] = raw.where(prior>=-.05,0.)
    lag = held.shift(fill_value=0)
    out['Delayed'] = day.where(lag==1,inverse.where(lag==-1,0.))
    for bp in [5,10,20]:
        out[f'{bp} bp'] = out.Original-(held!=0)*bp/10000
    return out


def check(p,o,cache):
    if cache is not None:
        for j,key,start in [(13,'Signal',3),(16,'Original',3),(27,'Unfiltered',3),(30,'Tracker',3)]:
            np.testing.assert_allclose(o[key].iloc[start:],cache.iloc[start:,j-2],rtol=0,atol=1e-9,err_msg=key)
        for j,key,start in [(21,'Original',2),(23,'Passive',0)]:
            np.testing.assert_allclose((100*(1+o[key]).cumprod()).iloc[start:],
                                       cache.iloc[start:,j-2],rtol=0,atol=1e-7)
    shock = p.copy()
    shock.iloc[-1,[1,3]] *= 1.1
    assert replay(shock).Held.equals(o.Held)


def analyze(o):
    returns = o.loc[:,'Original':]
    levels = 100*(1+returns).cumprod()
    dd = levels/levels.cummax()-1
    years = (o.index[-1]-o.index[0]).days/365.25
    stats = pd.DataFrame({'End':levels.iloc[-1],'Return':levels.iloc[-1]/100-1,
                          'CAGR':(levels.iloc[-1]/100)**(1/years)-1,
                          'Max DD':dd.min(),'Ann vol':returns.iloc[1:].std()*np.sqrt(252)})
    annual = (1+returns).groupby(o.index.year).prod()-1
    return stats,annual,levels,dd


def export(o,stats,annual,levels,dd,label):
    navy,green,orange = '#173650','#007B76','#B95025'
    fig,axes = plt.subplots(2,2,figsize=(14,8))
    fig.subplots_adjust(top=.79,bottom=.13,left=.08,right=.96,wspace=.23,hspace=.54)
    fig.text(.06,.92,'CorrCast   /   Emerging Market Price Parity',fontsize=24,weight='bold',color=navy)
    fig.text(.06,.86,f'{label}    •    {o.index[0]:%d %b %Y} – {o.index[-1]:%d %b %Y}    •    EEM AND EUM',color=green,weight='bold')
    a,b,c,d = axes.flat
    for ax,title in zip(axes.flat,['Growth of 100  /  log scale','Drawdown from peak (%)','Annual returns (%)','Round-trip cost per invested day  /  ending index']):
        ax.set_title(title,loc='left',pad=10,color=navy,weight='bold')
        ax.spines[:].set_visible(False)
        ax.grid(axis='y',alpha=.2)
        ax.tick_params(length=0,labelsize=9)
    for key,color in [('Passive',navy),('Unfiltered',orange),('Original',green)]:
        a.semilogy(levels.index,levels[key],color=color,label=key,lw=1.4)
        b.plot(dd.index,dd[key]*100,color=color,lw=1.2)
    a.legend(frameon=False)
    for key,color,offset in [('Passive',navy,-.2),('Original',green,.2)]:
        c.bar(annual.index+offset,annual[key]*100,width=.39,color=color)
    c.set_xticks(annual.index,[str(y)[-2:] for y in annual.index])
    vals = stats.loc[['Original','5 bp','10 bp','20 bp'],'End']
    bars = d.bar(['0 bp','5 bp','10 bp','20 bp'],vals,width=.6,color=[green,orange,orange,orange])
    d.bar_label(bars,fmt='%.1f',padding=4)
    d.set_ylim(0,max(vals)*1.2)
    fig.text(.06,.035,'Original uses the workbook filter. Unfiltered removes it. Passive tracks EEM price changes. The final year is partial.',color=navy)
    fig.savefig('parity.png',dpi=150)
    plt.close(fig)
    daily = o.join(levels.add_suffix(' index')).join(dd.add_suffix(' DD'))
    with pd.ExcelWriter('Parity_Review.xlsx',engine='xlsxwriter',datetime_format='yyyy-mm-dd') as writer:
        for name,frame in [('Summary',stats),('Annual',annual),('Daily',daily)]:
            frame.to_excel(writer,sheet_name=name)
            ws = writer.sheets[name]
            ws.freeze_panes(1,1)
            ws.set_column(0,0,18)
            for j,col in enumerate(frame.columns,1):
                fmt = '#,##0.00' if col.endswith('index') or col in ['Signal','Held','End'] else '0.00%'
                ws.set_column(j,j,19,writer.book.add_format({'num_format':fmt}))
            if name=='Summary':
                ws.write('A11',label)
                ws.write('A12','Held codes: 1 EEM, -1 EUM, 0 cash. Delayed uses the previous decision. Reset test counts the first session.')
                ws.insert_image('A14','parity.png',{'x_scale':.5,'y_scale':.5})
    daily.to_csv('daily.csv')


if __name__=='__main__':
    path = sys.argv[1] if len(sys.argv)>1 else None
    prices,cache = inputs(path)
    out = replay(prices)
    check(prices,out,cache)
    stats,annual,levels,dd = analyze(out)
    print(stats,annual[['Original','Passive']],out.Held.iloc[3:].value_counts(),sep='\n')
    export(out,stats,annual,levels,dd,'LOCAL DATA' if path else 'SYNTHETIC DEMO')
