import { useEffect, useRef, useState } from "react";
import { Camera, Download, ImagePlus } from "lucide-react";

export function PatientQR({ pid, name }) {
  const id = "CP-" + String(pid).padStart(4, "0");
  const [src, set] = useState("");
  const [error, warn] = useState(false);
  useEffect(() => {
    let current = true;
    import("qrcode").then(m => m.default.toDataURL(id, {
      width: 480, margin: 4, errorCorrectionLevel: "M"
    })).then(url => { if (current) set(url); }).catch(() => warn(true));
    return () => { current = false; };
  }, [id]);
  return <div className="qrPanel">
    <strong>{name}</strong>
    {src && <img src={src} alt={"CarePass QR for " + id} />}
    <h3>{id}</h3>
    {error && <p>QR unavailable. Staff can type the ID above.</p>}
    <p>This code contains only the profile ID. It cannot open a chart on its own.</p>
    {src && <a href={src} download={id + ".png"}><Download size={16}/> Download QR</a>}
  </div>;
}

export function ScanID({ onRead }) {
  const video = useRef(null), stream = useRef(null), generation = useRef(0);
  const [camera, setCamera] = useState(false), [message, say] = useState("");
  function stop() {
    generation.current++;
    stream.current?.getTracks().forEach(t => t.stop());
    stream.current = null;
    setCamera(false);
  }
  useEffect(() => () => {
    generation.current++;
    stream.current?.getTracks().forEach(t => t.stop());
  }, []);
  async function read(source, w, h, token) {
    const scale = Math.min(1, 1400/Math.max(w,h));
    const c = document.createElement("canvas");
    c.width = Math.round(w*scale); c.height = Math.round(h*scale);
    const ctx = c.getContext("2d");
    ctx.drawImage(source,0,0,c.width,c.height);
    const pixels = ctx.getImageData(0,0,c.width,c.height);
    const {default: decode} = await import("jsqr");
    if (token !== generation.current) return true;
    const qr = decode(pixels.data,c.width,c.height);
    if (!qr) return false;
    stop();
    if (!/^CP-[0-9]{4,8}$/.test(qr.data)) say("That isn't a CarePass ID. Try a patient QR code.");
    else { onRead(qr.data); say("ID scanned. Check it before continuing."); }
    return true;
  }
  async function start() {
    stop(); say(""); setCamera(true);
    const token = generation.current;
    try {
      const media = await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:"environment"}}});
      if (token !== generation.current) {media.getTracks().forEach(t=>t.stop());return;}
      stream.current = media;
      const v=video.current; v.srcObject=media; await v.play();
      while (token === generation.current) {
        if (v.videoWidth && await read(v,v.videoWidth,v.videoHeight,token)) break;
        await new Promise(done=>setTimeout(done,300));
      }
    } catch {
      if (token === generation.current) {stop();say("Camera unavailable. Choose a QR image or type the ID.");}
    }
  }
  async function photo(e) {
    const file=e.target.files[0];e.target.value="";
    if (!file) return;
    stop();say("");
    const token=generation.current;
    try {
      if(file.size>8*1024*1024)throw Error();
      const image=await createImageBitmap(file);
      try {
        if (!await read(image,image.width,image.height,token)) say("No code found. Try a clearer image.");
      } finally { image.close(); }
    } catch { say("Choose a readable QR image under 8 MB."); }
  }
  return <div className="scanID">
    <div className="qrActions">
      <button type="button" className="outline" onClick={camera?stop:start}><Camera size={16}/>{camera?"Stop camera":"Scan QR"}</button>
      <button type="button" className="outline" onClick={()=>document.getElementById("qrImage").click()}><ImagePlus size={16}/>QR image</button>
      <input hidden id="qrImage" type="file" accept="image/png,image/jpeg,image/webp" onChange={photo}/>
    </div>
    <video ref={video} hidden={!camera} playsInline muted/>
    {message && <small role="status">{message}</small>}
  </div>;
}
