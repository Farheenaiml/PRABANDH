export default {esbuild:{jsx:"automatic"},server:{proxy:{"/api":{target:"http://127.0.0.1:8000",ws:true,rewrite:p=>p.slice(4)}}}}
