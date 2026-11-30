import {afterEach,expect,test,vi} from 'vitest';
import {api,coordinates,json} from './api';
afterEach(()=>vi.unstubAllGlobals());
test('maps a zoomed image to original pixel coordinates',()=>{
  expect(coordinates(310,80,{left:10,top:20,width:400,height:120},64,16)).toEqual({x:48,y:8});
});
test('sends typed analysis requests and surfaces API errors',async()=>{
  const request=vi.fn().mockResolvedValueOnce(new Response('{"status":"ok"}'))
    .mockResolvedValueOnce(new Response('{"detail":"Dosya boş."}',{status:422}));
  vi.stubGlobal('fetch',request);
  expect(await api('/health')).toEqual({status:'ok'});
  await expect(api('/compare',json({left:'a',right:'b'}))).rejects.toThrow('Dosya boş.');
  expect(request).toHaveBeenLastCalledWith('/api/v1/compare',expect.objectContaining({method:'POST'}));
});
