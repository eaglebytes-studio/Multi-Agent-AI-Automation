'use strict';
const fs=require('node:fs/promises');
const path=require('node:path');
const crypto=require('node:crypto');
const {spawn}=require('node:child_process');

const ROOT=path.resolve(__dirname,'..');
const args=process.argv.slice(2);
function option(name,fallback){const i=args.indexOf(name);return i<0?fallback:args[i+1]}
const inputOption=option('--input-dir','');
const inputDir=inputOption?path.resolve(ROOT,inputOption):'';
const outputDir=path.join(ROOT,'public','media','optimized');
const manifestPath=path.join(outputDir,'manifest.json');
const ffmpeg=process.env.FFMPEG_PATH||'ffmpeg';
const ffprobe=process.env.FFPROBE_PATH||'ffprobe';
const supported=new Set(['.mp4','.m4v','.mov','.webm']);

function execute(command,parameters){
  return new Promise((resolve,reject)=>{
    const child=spawn(command,parameters,{windowsHide:true,stdio:['ignore','pipe','pipe']});
    let stdout='',stderr='';
    child.stdout.setEncoding('utf8').on('data',chunk=>{stdout+=chunk});
    child.stderr.setEncoding('utf8').on('data',chunk=>{stderr+=chunk});
    child.once('error',reject);
    child.once('close',code=>code===0?resolve({stdout,stderr}):reject(new Error(`${path.basename(command)} exited ${code}: ${stderr.trim()}`)));
  });
}
async function digest(file){return crypto.createHash('sha256').update(await fs.readFile(file)).digest('hex')}
async function promote(temp,stem,suffix,extension){
  const hash=(await digest(temp)).slice(0,12);
  const filename=`${stem}-${suffix}-${hash}.${extension}`;
  const destination=path.join(outputDir,filename);
  try{await fs.access(destination);await fs.rm(temp,{force:true})}
  catch{await fs.rename(temp,destination)}
  const stat=await fs.stat(destination);
  return{file:filename,url:`/media/optimized/${filename}`,bytes:stat.size,sha256:hash};
}
async function probe(source){
  const{stdout}=await execute(ffprobe,['-v','error','-select_streams','v:0','-show_entries','stream=codec_name,width,height,avg_frame_rate','-show_entries','format=duration','-of','json',source]);
  const info=JSON.parse(stdout),stream=info.streams?.[0],duration=Number(info.format?.duration);
  if(!stream||!Number.isFinite(duration)||duration<=0)throw new Error(`No usable video stream in ${path.basename(source)}`);
  return{duration,width:stream.width,height:stream.height,frameRate:stream.avg_frame_rate,codec:stream.codec_name}
}
async function encode(source,temp,maxWidth,maxHeight,crf){
  await execute(ffmpeg,['-hide_banner','-loglevel','error','-y','-i',source,'-map','0:v:0','-an','-vf',`scale=w='min(${maxWidth},iw)':h='min(${maxHeight},ih)':force_original_aspect_ratio=decrease:force_divisible_by=2`,'-c:v','libx264','-preset','medium','-crf',String(crf),'-pix_fmt','yuv420p','-movflags','+faststart',temp]);
}
async function poster(source,temp,time){
  await execute(ffmpeg,['-hide_banner','-loglevel','error','-y','-ss',String(time),'-i',source,'-map','0:v:0','-frames:v','1','-vf',"scale=w='min(1280,iw)':h='min(720,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",'-c:v','libwebp','-quality','76','-compression_level','6',temp]);
}
async function writeManifest(manifest){
  const temp=manifestPath+'.tmp';
  await fs.writeFile(temp,JSON.stringify(manifest,null,2)+'\n');
  await fs.rename(temp,manifestPath);
}
async function main(){
  if(!inputDir)throw new Error('Provide --input-dir pointing to a local folder of source videos.');
  const inputStat=await fs.stat(inputDir);
  if(!inputStat.isDirectory())throw new Error(`Input is not a directory: ${inputDir}`);
  if(inputDir===outputDir||outputDir.startsWith(inputDir+path.sep))throw new Error('Output directory must not be inside the input directory.');
  const files=(await fs.readdir(inputDir,{withFileTypes:true})).filter(entry=>entry.isFile()&&supported.has(path.extname(entry.name).toLowerCase())).map(entry=>entry.name).sort();
  if(!files.length)throw new Error(`No supported videos found in ${inputDir}`);
  await fs.mkdir(outputDir,{recursive:true});
  await fs.mkdir(path.dirname(manifestPath),{recursive:true});
  let manifest={version:1,sources:{}};
  try{manifest=JSON.parse(await fs.readFile(manifestPath,'utf8'))}
  catch(error){if(error.code!=='ENOENT')throw new Error(`Could not read media manifest ${manifestPath}: ${error.message}`)}
  if(manifest.version!==1||!manifest.sources||typeof manifest.sources!=='object')throw new Error('Existing media manifest has an unsupported format.');

  for(const filename of files){
    const source=path.join(inputDir,filename),stem=path.parse(filename).name.replace(/[^A-Za-z0-9_-]/g,'-');
    const original=await fs.stat(source),video=await probe(source);
    const desktopTemp=path.join(outputDir,`.${stem}-desktop-${process.pid}.tmp.mp4`);
    const mobileTemp=path.join(outputDir,`.${stem}-mobile-${process.pid}.tmp.mp4`);
    const posterTemp=path.join(outputDir,`.${stem}-poster-${process.pid}.tmp.webp`);
    try{
      await encode(source,desktopTemp,1280,720,26);
      await encode(source,mobileTemp,854,480,29);
      await poster(source,posterTemp,Math.min(1.5,video.duration*.15));
      const[desktop,mobile,preview]=await Promise.all([
        promote(desktopTemp,stem,'desktop','mp4'),
        promote(mobileTemp,stem,'mobile','mp4'),
        promote(posterTemp,stem,'poster','webp')
      ]);
      manifest.sources[filename]={
        sourceBytes:original.size,sourceSha256:await digest(source),durationSeconds:video.duration,
        sourceVideo:video,desktop,mobile,poster:preview
      };
      await writeManifest(manifest);
      console.log(`${filename}: ${original.size} B -> desktop ${desktop.bytes} B, mobile ${mobile.bytes} B, poster ${preview.bytes} B`);
    }finally{
      await Promise.all([desktopTemp,mobileTemp,posterTemp].map(file=>fs.rm(file,{force:true})));
    }
  }
}
main().catch(error=>{console.error('Media optimization failed:',error.message);process.exitCode=1});
