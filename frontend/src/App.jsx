import { useMemo, useRef, useState } from "react";
import Voicepanel from "./components/Voicepanel.jsx";
import { saveProfile } from "./api.js";

function Modal({open, onClose, children}){
  if(!open) return null;
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={e=>e.stopPropagation()}>{children}</div>
    </div>
  );
}

export default function App(){
  const sid = useMemo(()=>crypto.randomUUID(),[]);
  const [lang,setLang] = useState("auto");
  const [messages,setMessages] = useState([
    {role:"bot", text:"Namaste. Tap the mic and I’ll ask a few short questions, then we’ll talk about your health."}
  ]);
  const [modalOpen,setModalOpen]=useState(false);

  async function submitForm(e){
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    await saveProfile({
      session_id: sid,
      name: fd.get("name"),
      age: fd.get("age"),
      gender: fd.get("gender"),
      status: fd.get("status"),
      lang: fd.get("lang")
    });
    setLang(fd.get("lang") || "auto");
    setModalOpen(false);
    setMessages(m=>[...m,{role:"bot", text:"Thanks, I saved your details. What would you like to ask?"}]);
  }

  return (
    <div className="container">
      <div className="header">
        <div className="brand">
          <div className="logo"></div>
          <div>
            <div style={{fontWeight:600}}>Rural Health Assistant</div>
            <div className="badge">Prototype • Not a doctor</div>
          </div>
        </div>
        <div style={{display:"flex",gap:8}}>
          <button className="button" onClick={()=>setModalOpen(true)}>Fill Form</button>
        </div>
      </div>

      <div className="card">
        <div className="chat" id="chat">
          {messages.map((m,i)=>(
            <div className={`msg ${m.role}`} key={i}>
              <div className="bubble">{m.text}</div>
            </div>
          ))}
          <Voicepanel sid={sid} lang={lang} onMessage={(userText, botText)=>{
            setMessages(m=>[...m, {role:"user", text:userText}, {role:"bot", text:botText}]);
          }}/>
        </div>
      </div>

      <Modal open={modalOpen} onClose={()=>setModalOpen(false)}>
        <form onSubmit={submitForm}>
          <h3 style={{margin:0}}>Your details</h3>
          <input name="name" className="input" placeholder="Name"/>
          <input name="age" className="input" placeholder="Age" type="number" min="1" max="120"/>
          <select name="gender" className="input">
            <option value="">Gender</option><option>female</option><option>male</option><option>other</option>
          </select>
          <select name="status" className="input">
            <option value="">Status</option><option>medically fit</option><option>pregnant</option>
          </select>
          <select name="lang" className="input" defaultValue="auto">
            <option value="auto">Language: auto</option>
            <option value="en">English</option><option value="hi">Hindi</option><option value="or">Odia</option>
          </select>
          <div className="controls">
            <button type="button" className="button" onClick={()=>setModalOpen(false)}>Cancel</button>
            <button className="button primary">Save</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
