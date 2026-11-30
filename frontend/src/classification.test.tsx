import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {expect,test} from 'vitest';
import {Classification} from './classification';

test('shows that the model has not been trained',()=>{
  const result=renderToStaticMarkup(<Classification status="untrained" decision="unknown" tr/>);
  expect(result).toContain('Eğitilmemiş');
  expect(result).toContain('data-classification="untrained"');
});
test('identifies demonstration output in English',()=>{
  expect(renderToStaticMarkup(<Classification status="demo" decision="unknown" tr={false}/>)).toContain('Synthetic demo');
});
