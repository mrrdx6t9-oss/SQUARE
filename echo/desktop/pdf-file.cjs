// Read a single user-picked PDF snapshot locally; do not hand paths or bytes to the renderer.
const fs=require('node:fs'),path=require('node:path');
const MAX_PDF_BYTES=10*1024*1024;
function validPdf(data){return Buffer.isBuffer(data)&&data.length>5&&data.length<=MAX_PDF_BYTES&&data.subarray(0,5).equals(Buffer.from('%PDF-'));}
function readPdf(file){
  if(typeof file!=='string'||!path.isAbsolute(file)||path.extname(file).toLowerCase()!=='.pdf')return {ok:false,text:'Select a PDF file.'};
  let fd;
  try{
    if(!fs.statSync(file).isFile())return {ok:false,text:'Select a regular PDF file.'};
    fd=fs.openSync(file,fs.constants.O_RDONLY|(fs.constants.O_NONBLOCK||0));
    const st=fs.fstatSync(fd);
    if(!st.isFile()||st.size>MAX_PDF_BYTES)return {ok:false,text:'Choose a regular PDF no larger than 10 MiB.'};
    const buffer=Buffer.allocUnsafe(st.size+1);let read=0;
    while(read<buffer.length){const n=fs.readSync(fd,buffer,read,buffer.length-read,null);if(!n)break;read+=n;}
    if(read!==st.size)return {ok:false,text:'The PDF changed while being read. Choose it again.'};
    const data=buffer.subarray(0,read);
    if(!validPdf(data))return {ok:false,text:'The selected file is not a supported PDF.'};
    const name=path.basename(file).replace(/[\p{C}]/gu,'').slice(0,180)||'Selected PDF';
    return {ok:true,name,data};
  }catch{return {ok:false,text:'Could not read the selected PDF.'};}
  finally{if(fd!==undefined)try{fs.closeSync(fd);}catch{}}
}
module.exports={readPdf,validPdf,MAX_PDF_BYTES};
