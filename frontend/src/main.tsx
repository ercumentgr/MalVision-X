import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {AreaChart,Area,BarChart,Bar,XAxis,YAxis,Tooltip,ResponsiveContainer} from 'recharts';
import {Activity, Aperture, Binary, BookOpen, ChartNoAxesCombined, ChevronDown, Database, FileScan, Files, Fingerprint, FlaskConical, Globe2, Layers3, LayoutDashboard, ScanLine, Shield, SlidersHorizontal, UploadCloud, Workflow} from 'lucide-react';
import {api,base,coordinates,json,src} from './api';
import './style.css';
import {Classification} from './classification';
import {labTheory} from './labTheory';

const pages = [
  ['Overview','Genel Bakış',LayoutDashboard], ['File Analysis','Dosya Analizi',FileScan],
  ['Image Processing Lab','Görüntü İşleme Laboratuvarı',FlaskConical], ['PE Explorer','PE Gezgini',Binary],
  ['Entropy Analysis','Entropi Analizi',Activity], ['Region Inspector','Bölge İnceleme',ScanLine],
  ['Malware Classification','Zararlı Yazılım Sınıflandırma',Shield], ['Variant Comparison','Varyant Karşılaştırma',Layers3],
  ['Threat Intelligence','Tehdit İstihbaratı',Fingerprint], ['Dataset Management','Veri Seti Yönetimi',Database],
  ['Model Training','Model Eğitimi',Workflow], ['Experiment Results','Deney Sonuçları',ChartNoAxesCombined],
  ['Analysis History','Analiz Geçmişi',Files], ['Reports','Raporlar',BookOpen], ['Settings','Ayarlar',SlidersHorizontal],
] as const;
const algorithms = ['Sobel','Prewitt','Roberts','Scharr','Laplacian','Canny','Equalization','CLAHE','Mean','Gaussian',
  'Median','Bilateral','Sharpen','High pass','Low pass','Global threshold','Adaptive threshold','Otsu','Erosion','Dilation','Opening','Closing','Morphological gradient'];
type Prediction = {decision:string;status:string;version:string|null;tasks:Record<string,{label:string;confidence:number;contributions:{feature:string;delta:number}[]}>};
type Short = { id:string;filename:string;size:number;ms:number;analyzed_at:string; hashes:Record<string,string>;prediction:Prediction };
type Region = {start:number;end:number;entropy:number;mean:number;std:number;section:string|null;score:number;driver:string};
type Section = {name:string;start:number;end:number;entropy?:number;permissions?:string};
type Detail = Short & {width:number;pe:{valid:boolean;sections:Section[];header_end:number};regions:Region[];
  features:{histogram:number[];edges:Record<string,number>;texture:Record<string,number|number[]>;frequency:Record<string,number>;entropy:{global:number}};
  rgb_histogram:number[][];bits:Record<string,{fraction:number;entropy:number}>;resolutions:Record<string,number>};
type Images = Record<string,string>;
type Job = {id:string;status:string;progress:number;error?:string;result?:{analysis_id?:string}};
type Pixel = {offset:number;hex:string;decimal:number;binary:string;section:Section|null;regions:Region[]};
type LabResult = {image:string;density?:number;ms?:number;max_error?:number;kernel_x?:number[][];kernel_y?:number[][];steps?:unknown;components?:number[][];gradient_images?:Images};
type Match = {id:string;filename:string;ssim:number;entropy_difference:number};
type Experiment = {version:string;variants?:unknown;unknown_family?:unknown;metrics:Record<string,Record<string,{selected:string;test:{macro_f1:number;accuracy:number}}>>};

function JsonPanel({value}: {value:unknown}) {return <pre>{JSON.stringify(value,null,2)}</pre>;}
function Picture({image,name}: {image?:string;name:string}) {
  return image ? <figure><img src={src(image)} alt={name}/><figcaption>{name}</figcaption></figure> : null;
}
function Viewer({image,layer,detail,overlay,capture,flagRegions=false}: {image:string;layer:string;detail:Detail;overlay:boolean;capture:(x:number,y:number)=>void;flagRegions?:boolean}) {
  const [zoom,setZoom]=useState(1);
  const [pan,setPan]=useState<{x:number;y:number;left:number;top:number}|null>(null);
  const height=Math.ceil(detail.size/(detail.width*(layer==='rgb'?3:1)));
  const mapped=layer==='grayscale'||layer==='rgb'||layer.startsWith('bit')||layer==='entropy'||layer==='anomaly'||layer==='anomaly_mask';
  const sections:Section[]=overlay&&mapped?[{name:'PE Header',start:0,end:detail.pe.header_end},...detail.pe.sections]:[];
  const flags:Section[]=flagRegions ? [...detail.regions].filter(r=>r.score>=3.5).sort((a,b)=>b.score-a.score)
    .slice(0,100).map(r=>({name:r.driver+' · '+r.score.toFixed(2),start:r.start,end:r.end})):[];
  const rectangles=[...sections,...flags].flatMap((s,index)=>{
    if(s.end<=s.start) return [];
    const channels=layer==='rgb'?3:1, w=detail.width, first=Math.floor(s.start/channels), end=Math.ceil(s.end/channels);
    const y0=Math.floor(first/w), y1=Math.floor((end-1)/w), x0=first%w, x1=(end-1)%w+1;
    const blocks=y0===y1?[[x0,y0,x1-x0,1]]:[[x0,y0,w-x0,1],[0,y0+1,w,y1-y0-1],[0,y1,x1,1]];
    return blocks.filter(b=>b[3]>0).map(([x,y,width,h],i)=><rect key={index+'-'+i} x={x} y={y} width={width} height={h} fill={['#22d3ee','#f97316','#8b5cf6','#34d399'][index%4]} fillOpacity={flagRegions?0:.3} stroke={flagRegions?'#f9af40':'#9cecff'} strokeWidth=".35"><title>{s.name}</title></rect>);
  });
  return <><label>Zoom <input type="range" min="1" max="5" step=".25" value={zoom} onChange={e=>setZoom(+e.target.value)}/></label>
    <div className="canvas" onPointerDown={e=>{if(e.button===1||e.shiftKey){e.preventDefault();e.currentTarget.setPointerCapture(e.pointerId);setPan({x:e.clientX,y:e.clientY,left:e.currentTarget.scrollLeft,top:e.currentTarget.scrollTop});}}}
      onPointerMove={e=>{if(pan){e.currentTarget.scrollLeft=pan.left+pan.x-e.clientX;e.currentTarget.scrollTop=pan.top+pan.y-e.clientY;}}}
      onPointerUp={()=>setPan(null)} onPointerCancel={()=>setPan(null)}>
      <div className="raster" style={{width:Math.round(420*zoom)}}>
        <img draggable={false} src={src(image)} alt={layer} onClick={e=>{
          if(!mapped||e.shiftKey) return;
          const pos=coordinates(e.clientX,e.clientY,e.currentTarget.getBoundingClientRect(),detail.width,height);
          capture(pos.x,pos.y);
        }}/>
        {rectangles.length>0&&<svg viewBox={`0 0 ${detail.width} ${height}`} preserveAspectRatio="none">{rectangles}</svg>}
      </div>
    </div></>;
}

function App(){
  const [language,setLanguage]=useState(localStorage.getItem('mv-language')||'tr');
  const tr=language==='tr';
  const t=(turkish:string,english:string)=>tr?turkish:english;
  const [page,setPage]=useState(0);
  const [history,setHistory]=useState<Short[]>([]);
  const [id,setId]=useState('');
  const [detail,setDetail]=useState<Detail>();
  const [images,setImages]=useState<Images>({});
  const [layer,setLayer]=useState('grayscale');
  const [overlay,setOverlay]=useState(true);
  const [pixels,setPixels]=useState<Pixel[]>([]);
  const [pixelPoint,setPixelPoint]=useState<{x:number;y:number}>();
  const [error,setError]=useState('');
  const [status,setStatus]=useState('');
  const [busy,setBusy]=useState(false);
  const [jobId,setJobId]=useState('');
  const [online,setOnline]=useState(false);
  const [demo,setDemo]=useState(false);
  const [rerun,setRerun]=useState(false);
  const [width,setWidth]=useState(0);
  const [windowSize,setWindowSize]=useState(1024);
  const [algorithm,setAlgorithm]=useState('Sobel');
  const [kernel,setKernel]=useState(3);
  const [labPoint,setLabPoint]=useState({x:64,y:64});
  const [lab,setLab]=useState<LabResult>();
  const [second,setSecond]=useState('');
  const [comparison,setComparison]=useState<{difference:string;[name:string]:unknown}>();
  const [right,setRight]=useState<Images>({});
  const [labelText,setLabelText]=useState('[]');
  const [seed,setSeed]=useState(42);
  const [model,setModel]=useState<{status:string;metrics?:unknown}>({status:'untrained'});
  const [matches,setMatches]=useState<Match[]>([]);
  const [experiments,setExperiments]=useState<Experiment[]>([]);
  const refresh=async()=>{const all:Short[]=[]; for(let offset=0;;offset+=100){const batch=await api<Short[]>('/analyses?limit=100&offset='+offset);all.push(...batch);if(batch.length<100)break;}setHistory(all);};
  const fail=(reason:unknown)=>setError(String(reason instanceof Error?reason.message:reason));
  useEffect(()=>{api('/health').then(()=>setOnline(true)).catch(fail);refresh().catch(fail);api<typeof model>('/models/status').then(setModel).catch(fail);},[]);
  useEffect(()=>{
    setDetail(undefined);setImages({});setPixels([]);setPixelPoint(undefined);setComparison(undefined);
    if(!id) return;
    let current=true;
    Promise.all([api<Detail>('/analyses/'+id),api<Images>('/analyses/'+id+'/images')])
      .then(([d,i])=>{if(current){setDetail(d);setImages(i);}}).catch(e=>{if(current)fail(e);});
    return ()=>{current=false;};
  },[id]);
  useEffect(()=>{
    if(page!==2||!id)return;
    let current=true;
    api<LabResult>(`/analyses/${id}/lab?algorithm=${encodeURIComponent(algorithm)}&size=${kernel}&x=${labPoint.x}&y=${labPoint.y}`)
      .then(data=>{if(current)setLab(data);}).catch(e=>{if(current)fail(e);});
    return ()=>{current=false;};
  },[page,id,algorithm,kernel,labPoint]);
  useEffect(()=>{
    if(page===8&&id) api<Match[]>('/analyses/'+id+'/similar').then(setMatches).catch(fail);
    if(page===11) api<Experiment[]>('/experiments').then(setExperiments).catch(fail);
  },[page,id]);
  function changePage(index:number){setPage(index);setError('');setStatus('');setPixels([]);setPixelPoint(undefined);}
  async function wait(job:Job) {
    setJobId(job.id);
    try {
      while (job.status==='Queued'||job.status==='Running') {
        setStatus(job.status+' · '+job.progress+'%');
        await new Promise(resolve=>setTimeout(resolve,400));
        job=await api<Job>('/jobs/'+job.id);
      }
      setStatus(job.status);
      if(job.status==='Failed')throw new Error(job.error);
      return job.result;
    } finally {setJobId('');}
  }
  async function upload(file?:File, sample=false) {
    if(!file||busy)return;
    setError('');setBusy(true);
    try{
      const form=new FormData();
      form.append('file',file);form.append('demo',String(demo||sample));
      form.append('width',String(width));form.append('window',String(windowSize));form.append('rerun',String(rerun));
      const result=await wait(await api<Job>('/analyze',{method:'POST',body:form}));
      if(result?.analysis_id){setId(result.analysis_id);setPage(1);await refresh();}
    }catch(e){fail(e);}finally{setBusy(false);}
  }
  async function train(experiment:boolean) {
    setBusy(true);setError('');
    try{
      await wait(await api<Job>(experiment?'/experiments/run':'/models/train',json({seed})));
      setModel(await api('/models/status'));
      if(experiment)setExperiments(await api('/experiments'));
    }catch(e){fail(e);}finally{setBusy(false);}
  }
  const selectAnalysis=(value:string)=>{setId(value);setError('');};
  const selector=(value:string,onChange:(v:string)=>void)=><select aria-label={t('Analiz seç','Select analysis')} value={value} onChange={e=>onChange(e.target.value)}>
    <option value="">{t('Analiz seç','Select analysis')}</option>{history.map(a=><option key={a.id} value={a.id}>{a.filename} · {a.hashes.sha256.slice(0,8)}</option>)}</select>;
  const table=(items:Short[],deletable=false)=><div className="table-scroll"><table><thead><tr><th>{t('Dosya','File')}</th><th>SHA-256</th><th>{t('Sınıflandırma','Classification')}</th><th>{t('Süre','Duration')}</th>{deletable&&<th/>}</tr></thead><tbody>
    {items.map(a=><tr key={a.id}><td><button className="link" onClick={()=>{selectAnalysis(a.id);changePage(1);}}>{a.filename}</button></td><td className="mono">{a.hashes.sha256.slice(0,16)}</td><td><Classification {...a.prediction} tr={tr}/></td><td>{a.ms.toFixed(1)} ms</td>
      {deletable&&<td><button onClick={async()=>{if(confirm(t('Bu analiz silinsin mi?','Delete this analysis?'))){try{await api('/analyses/'+a.id,{method:'DELETE'});if(id===a.id)setId('');await refresh();}catch(e){fail(e);}}}}>{t('Sil','Delete')}</button></td>}</tr>)}</tbody></table>
    {!items.length&&<p className="muted">{t('Henüz bir analiz kaydedilmedi.','No analyses yet.')}</p>}</div>;
  const drop=<div className="drop" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();void upload(e.dataTransfer.files[0]);}}>
    <UploadCloud size={30}/><div><strong>{t('EXE veya DLL dosyasını sürükle','Drop an EXE or DLL file')}</strong><small>{t('En fazla 2 MiB · Statik analiz','Up to 2 MiB · Static analysis')}</small></div>
    <label className="primary file">{t('Dosya seç','Choose file')}<input type="file" accept={demo?undefined:'.exe,.dll'} disabled={busy} onChange={e=>{void upload(e.target.files?.[0]);e.target.value='';}}/></label>
    <button disabled={busy} onClick={()=>{const bytes=Uint8Array.from({length:16384},(_,i)=>i<8192?(i%32)*4:(i*73+Math.floor(i/64)*29)%256);void upload(new File([bytes],'synthetic-pattern.bin'),true);}}>{t('Sentetik örnek','Synthetic sample')}</button>
  </div>;
  const histogram=detail&&<ResponsiveContainer width="100%" height={200}><BarChart data={detail.features.histogram.map((p,i)=>({i,p,r:detail.rgb_histogram[0][i],g:detail.rgb_histogram[1][i],b:detail.rgb_histogram[2][i]}))}><XAxis dataKey="i" tick={{fill:'#92a5ba',fontSize:11}}/><YAxis tick={{fill:'#92a5ba',fontSize:11}}/><Tooltip contentStyle={{background:'#111e2e'}}/><Bar dataKey="p" fill="#47d8d1"/></BarChart></ResponsiveContainer>;
  return <div className="app">
    <aside><div className="brand"><span><Aperture size={23}/></span><div>MalVision <b>X</b><small>{t('STATİK ANALİZ','STATIC ANALYSIS')}</small></div></div>
      <nav>{pages.map(([en,turkish,Icon],i)=><button key={en} className={page===i?'active':''} onClick={()=>changePage(i)}><Icon size={16}/>{tr?turkish:en}</button>)}</nav>
      <div className="local"><i className={online?'online':''}/>{online?t('Yerel API bağlı','Local API connected'):t('API bağlantısı yok','API disconnected')}</div></aside>
    <main><header><span>MalVision X <ChevronDown size={12}/> {tr?pages[page][1]:pages[page][0]}</span><button onClick={()=>{const next=tr?'en':'tr';setLanguage(next);localStorage.setItem('mv-language',next);document.documentElement.lang=next;}}><Globe2 size={15}/> {tr?'EN':'TR'}</button></header>
    <div className="content"><h1>{tr?pages[page][1]:pages[page][0]}</h1>
    {error&&<p className="error" role="alert">{error}</p>}{status&&<p className="status" role="status">{status} {jobId&&<button onClick={()=>api('/jobs/'+jobId,{method:'DELETE'}).catch(fail)}>{t('Sıradaki işi iptal et','Cancel queued job')}</button>}</p>}
    {[1,2,3,4,5,6,7,8,13].includes(page)&&<div className="toolbar">{selector(id,selectAnalysis)}{page===7&&selector(second,value=>{setSecond(value);setComparison(undefined);})}</div>}
    {page===0&&<>
      <div className="cards">{[
        [t('Toplam analiz','Total analyses'),history.length],
        [t('Zararlı','Malware'),history.filter(a=>a.prediction.decision==='malware').length],
        [t('Zararsız','Benign'),history.filter(a=>a.prediction.decision==='benign').length],
        [t('Bilinmeyen / anormal','Unknown / anomalous'),history.filter(a=>['unknown','anomalous'].includes(a.prediction.decision)).length],
      ].map(([label,value],i)=><article key={label}><small>{label}</small><strong>{value}</strong><span className="card-icon">{i===0?<FileScan size={19}/>:i===1?<Shield size={19}/>:i===2?<Fingerprint size={19}/>:<Activity size={19}/>}</span></article>)}</div>
      {drop}
      <div className="split"><section><h2>{t('Ortalama analiz süresi','Mean analysis time')}</h2><strong>{history.length?(history.reduce((a,b)=>a+b.ms,0)/history.length).toFixed(1)+' ms':'—'}</strong></section>
      <section><h2>{t('Model durumu','Model status')}</h2><strong>{model.status==='untrained'?t('Eğitilmemiş','Untrained'):t('Eğitilmiş','Trained')}</strong>
      {Boolean(model.metrics)&&<button onClick={()=>changePage(10)}>{t('Metrikler','Metrics')}</button>}</section></div>
      {history.some(a=>a.prediction.tasks.family)&&<section><h2>{t('Aile dağılımı','Family distribution')}</h2>
        <JsonPanel value={history.reduce<Record<string,number>>((counts,a)=>{const f=a.prediction.tasks.family?.label;if(f&&f!=='unknown')counts[f]=(counts[f]||0)+1;return counts;},{})}/></section>}
      <section><h2>{t('Son analizler','Recent analyses')}</h2>{table(history.slice(0,8))}</section></>}
    {page===1&&<>{drop}{detail&&<><section>
      <h2>{detail.filename}</h2><div className="toolbar"><select aria-label={t('Görüntü katmanı','Image layer')} value={layer} onChange={e=>{setLayer(e.target.value);setPixels([]);setPixelPoint(undefined);}}>{Object.keys(images).map(name=><option key={name}>{name}</option>)}</select>
      <label><input type="checkbox" checked={overlay} onChange={e=>setOverlay(e.target.checked)}/> PE overlay</label></div>
      {images[layer]&&<Viewer detail={detail} image={images[layer]} layer={layer} overlay={overlay} capture={(x,y)=>{
        setPixels([]);setPixelPoint({x,y});api<Pixel[]>(`/analyses/${id}/pixel?x=${x}&y=${y}&rgb=${layer==='rgb'}`).then(setPixels).catch(fail);
      }}/>} {pixels.length>0&&<JsonPanel value={{...pixelPoint,bytes:pixels}}/>}<JsonPanel value={{size:detail.size,width:detail.width,...detail.hashes}}/></section>
      <section><h2>Histogram</h2>{histogram}<details><summary>RGB histogram</summary><JsonPanel value={detail.rgb_histogram}/></details></section>
      <div className="split"><section><h2>{t('Doku','Texture')}</h2><JsonPanel value={detail.features.texture}/></section>
      <section><h2>{t('Frekans ve kenarlar','Frequency and edges')}</h2><JsonPanel value={{...detail.features.frequency,edges:detail.features.edges,resolutions:detail.resolutions,bit_planes:detail.bits}}/></section></div>
      <section><h2>{t('Sınıflandırma','Classification')}</h2><JsonPanel value={detail.prediction}/>
        <button onClick={()=>changePage(5)}>{t('Bölgeler','Regions')}</button> <button onClick={()=>changePage(8)}>{t('Benzer analizler','Similar analyses')}</button></section></>}</>}
    {page===2&&id&&<><section><div className="toolbar"><select aria-label={t('Algoritma','Algorithm')} value={algorithm} onChange={e=>{setAlgorithm(e.target.value);if(kernel===7&&['Sobel','Prewitt'].includes(e.target.value))setKernel(3);}}>{algorithms.map(a=><option key={a}>{a}</option>)}</select>
      <label>{t('Kernel boyutu','Kernel size')} <select value={kernel} disabled={['Roberts','Scharr','Laplacian','Canny'].includes(algorithm)} onChange={e=>setKernel(+e.target.value)}>{(['Sobel','Prewitt'].includes(algorithm)?[3,5]:[3,5,7]).map(n=><option key={n}>{n}</option>)}</select></label></div>
      <p><code>{labTheory[algorithm][0]}</code> · {labTheory[algorithm][tr?1:2]}</p>
      <p className="muted">{t('Komşuluk ve çarpım adımlarını görmek için model görüntüsünde bir piksel seç.','Select a model-image pixel to inspect the neighborhood and products.')}</p>
      <div className="split">{images.model&&<figure><img src={src(images.model)} alt={t('Model girdisi','Model input')} onClick={e=>setLabPoint(coordinates(e.clientX,e.clientY,e.currentTarget.getBoundingClientRect(),128,128))}/><figcaption>x={labPoint.x}, y={labPoint.y}</figcaption></figure>}
      <Picture image={lab?.image} name={algorithm}/></div>
      {lab?.gradient_images&&<div className="split">{Object.entries(lab.gradient_images).map(([axis,image])=><Picture key={axis} image={image} name={axis}/>)}</div>}
      {lab&&<JsonPanel value={Object.fromEntries(Object.entries(lab).filter(([key])=>key!=='image'&&key!=='gradient_images'))}/>}</section></>}
    {page===3&&detail&&<section><h2>Portable Executable</h2><p className="muted">{t('İmza alanı varlığı, doğrulama sonucu değildir.','Signature directory presence does not establish verification.')}</p><JsonPanel value={detail.pe}/></section>}
    {page===4&&detail&&<section><h2>{t('Pencere entropisi','Window entropy')} · {detail.features.entropy.global.toFixed(3)} bit</h2>
      <p className="muted">{t('Meşru sıkıştırılmış veya şifrelenmiş içerik de yüksek entropili olabilir.','Legitimate compressed or encrypted content can have high entropy.')}</p>
      <ResponsiveContainer width="100%" height={210}><AreaChart data={detail.regions}><XAxis dataKey="start"/><YAxis domain={[0,8]}/><Tooltip contentStyle={{background:'#111e2e'}}/><Area dataKey="entropy" fill="#096f78" stroke="#48dcd0"/></AreaChart></ResponsiveContainer>
      <Picture image={images.entropy} name={t('Entropi ısı haritası','Entropy heatmap')}/></section>}
    {page===5&&detail&&<section><h2>{t('Bölgesel sapmalar','Regional deviations')}</h2><p className="muted">{t('Kutular, en az 3,5 sapma skoru alan byte aralıklarını gösterir.','Boxes mark byte ranges with a deviation score of at least 3.5.')}</p>
      {images.anomaly&&<Viewer detail={detail} image={images.anomaly} layer="anomaly" overlay={false} flagRegions capture={(x,y)=>{setPixelPoint({x,y});api<Pixel[]>(`/analyses/${id}/pixel?x=${x}&y=${y}`).then(setPixels).catch(fail);}}/>}
      {pixels.length>0&&<JsonPanel value={{...pixelPoint,bytes:pixels}}/>}
      <div className="table-scroll"><table><thead><tr>{['Start','End','Section','Entropy','Score','Driver'].map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{[...detail.regions].sort((a,b)=>b.score-a.score).slice(0,100).map(r=><tr key={r.start}><td>{r.start}</td><td>{r.end}</td><td>{r.section??'—'}</td><td>{r.entropy.toFixed(2)}</td><td>{r.score.toFixed(2)}</td><td>{r.driver}</td></tr>)}</tbody></table></div></section>}
    {page===6&&detail&&<section><h2>{t('Model kararı','Model decision')}</h2><p><Classification {...detail.prediction} tr={tr}/></p><JsonPanel value={detail.prediction}/>
      {Object.entries(detail.prediction.tasks).filter(([,task])=>task.contributions.length).map(([name,task])=><div key={name}><h3>{name}</h3><ResponsiveContainer width="100%" height={220}><BarChart layout="vertical" data={task.contributions}><XAxis type="number"/><YAxis type="category" dataKey="feature" width={170}/><Tooltip contentStyle={{background:'#111e2e'}}/><Bar dataKey="delta" fill="#47d8d1"/></BarChart></ResponsiveContainer></div>)}</section>}
    {page===7&&<section><p className="muted">{t('Görsel benzerlik aile üyeliğini tek başına kanıtlamaz.','Visual similarity alone does not establish family membership.')}</p>
      <button className="primary" disabled={!id||!second||busy} onClick={async()=>{setBusy(true);setError('');try{const [result,other]=await Promise.all([api<typeof comparison>('/compare',json({left:id,right:second})),api<Images>('/analyses/'+second+'/images')]);setComparison(result);setRight(other);}catch(e){fail(e);}finally{setBusy(false);}}}>{t('Karşılaştır','Compare')}</button>
      {comparison&&<><div className="three"><Picture image={images.model} name={detail?.filename||id}/><Picture image={right.model} name={history.find(a=>a.id===second)?.filename||second}/><Picture image={comparison.difference} name={t('Fark haritası','Difference map')}/></div>
        <JsonPanel value={Object.fromEntries(Object.entries(comparison).filter(([key])=>key!=='difference'))}/></>}</section>}
    {page===8&&id&&<section><h2>{t('Geçmişteki en benzer analizler','Most similar past analyses')}</h2>
      <table><thead><tr><th>{t('Dosya','File')}</th><th>SSIM</th><th>Δ H</th></tr></thead><tbody>{matches.map(m=><tr key={m.id}><td><button className="link" onClick={()=>{selectAnalysis(m.id);changePage(1);}}>{m.filename}</button></td><td>{m.ssim.toFixed(4)}</td><td>{m.entropy_difference.toFixed(4)}</td></tr>)}</tbody></table></section>}
    {page===9&&<section><h2>{t('Yerel etiket bildirimi','Local label manifest')}</h2><p className="muted">{t('Analiz kimliklerini kullan. Yakın kopyalara aynı group değerini ver. İçe aktarma mevcut bildirimi değiştirir.','Use analysis IDs. Give related samples the same group. Import replaces the current manifest.')}</p>
      <textarea aria-label="JSON manifest" spellCheck={false} value={labelText} onChange={e=>setLabelText(e.target.value)} placeholder='[{"analysis_id":"…","label":"benign","group":"vendor-release-1"}]'/>
      <button className="primary" onClick={async()=>{setError('');try{const result=await api('/datasets/import',json(JSON.parse(labelText)));setStatus(JSON.stringify(result));}catch(e){fail(e);}}}>{t('İçe aktar','Import')}</button>
      <details><summary>{t('Kayıtlı analiz kimlikleri','Stored analysis IDs')}</summary><JsonPanel value={history.map(a=>({analysis_id:a.id,filename:a.filename}))}/></details></section>}
    {(page===10||page===11)&&<section><div className="toolbar"><label>{t('Rastgelelik tohumu','Random seed')} <input type="number" min={0} max={4294967295} value={seed} onChange={e=>setSeed(+e.target.value)}/></label>
      <button disabled={busy} className="primary" onClick={()=>void train(page===11)}>{page===11?t('Deneyi çalıştır','Run experiment'):t('Modeli eğit','Train model')}</button>
      {page===11&&<><a href={base+'/experiments?format=csv'}>CSV</a><a href={base+'/experiments'}>JSON</a></>}</div>
      {page===10?<JsonPanel value={model}/>:experiments.map(exp=><div key={exp.version}><h3 className="mono">{exp.version}</h3>
        {Object.entries(exp.metrics).map(([task,configs])=><div key={task}><h3>{task}</h3><ResponsiveContainer width="100%" height={280}><BarChart layout="vertical" data={Object.entries(configs).map(([name,value])=>({name,f1:value.test.macro_f1}))}><YAxis type="category" dataKey="name" width={125}/><XAxis type="number" domain={[0,1]}/><Tooltip contentStyle={{background:'#111e2e'}}/><Bar dataKey="f1" fill="#47d8d1"/></BarChart></ResponsiveContainer></div>)}
        <details><summary>{t('Deney ölçümleri','Experiment metrics')}</summary><JsonPanel value={{metrics:exp.metrics,variants:exp.variants,unknown_family:exp.unknown_family}}/></details></div>)}</section>}
    {page===12&&<section>{table(history,true)}</section>}
    {page===13&&id&&<section><h2>{detail?.filename}</h2><div className="toolbar"><a className="primary" href={base+'/reports/'+id+'?format=pdf'}>PDF</a><a href={base+'/reports/'+id} target="_blank" rel="noreferrer">JSON</a></div></section>}
    {page===14&&<section><h2>{t('Yükleme ayarları','Upload settings')}</h2><div className="settings">
      <label>{t('Genişlik (0 = otomatik)','Width (0 = adaptive)')} <input type="number" min={0} max={1024} value={width} onChange={e=>setWidth(+e.target.value)}/></label>
      <label>{t('Entropi penceresi (byte)','Entropy window (bytes)')} <input type="number" min={256} max={16384} value={windowSize} onChange={e=>setWindowSize(+e.target.value)}/></label>
      <label><input type="checkbox" checked={demo} onChange={e=>setDemo(e.target.checked)}/> {t('Ham byte örneklerine izin ver','Allow raw byte samples')}</label>
      <label><input type="checkbox" checked={rerun} onChange={e=>setRerun(e.target.checked)}/> {t('Mevcut analizi yenile','Refresh existing analysis')}</label>
      </div></section>}
    </div></main></div>;
}
createRoot(document.getElementById('root')!).render(<App/>);
