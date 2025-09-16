import { useState } from "react";
import { ingest } from "../api";

export default function UploadPanel(){
  const [msg, setMsg] = useState("");
  async function up(e){
    const files = Array.from(e.target.files || []);
    if(!files.length) return;
    const r = await ingest(files);
    setMsg(r.status);
  }
  return (
    <div>
      <strong>Upload PDFs / TXT</strong><br/>
      <input type="file" multiple onChange={up} accept=".pdf,.txt"/>
      <div style={{marginTop:8, fontSize:14}}>{msg}</div>
    </div>
  )
}
