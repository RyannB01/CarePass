const { createWorker, PSM } = require("tesseract.js");
const path = require("path");
(async () => {
  const worker = await createWorker("eng", 1, {
    langPath: path.join(
      __dirname,
      "node_modules",
      "@tesseract.js-data",
      "eng",
      "4.0.0",
    ),
    cacheMethod: "none",
    gzip: true,
  });
  try {
    await worker.setParameters({ tessedit_pageseg_mode: PSM.SINGLE_BLOCK });
    const chunks = [];
    for await (const chunk of process.stdin) chunks.push(chunk);
    const input = Buffer.concat(chunks);
    const batch = input[0] === 91;
    const images = batch ? JSON.parse(input.toString()).map(s=>Buffer.from(s,"base64")) : [input];
    const readings = [];
    for(const image of images){
      const {data}=await worker.recognize(image, {}, { text:true, tsv:true });
      readings.push({text:data.text.slice(0,12000),confidence:data.confidence,tsv:(data.tsv||"").slice(0,300000)});
    }
    console.log(JSON.stringify(batch ? readings : readings[0]));
  } finally {
    await worker.terminate();
  }
})().catch((err) => {
  console.error(err.message);
  process.exit(1);
});
