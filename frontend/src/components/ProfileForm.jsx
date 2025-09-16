import { useState } from "react";
import { saveProfile } from "../api";

export default function ProfileForm({ sid, onSaved }) {
  const [name, setName] = useState("");
  const [age, setAge] = useState("");
  const [gender, setGender] = useState("");
  const [status, setStatus] = useState("");
  const [lang, setLang] = useState("auto");

  async function onSubmit(e){
    e.preventDefault();
    await saveProfile({ session_id: sid, name, age, gender, status, lang });
    onSaved?.({ name, age, gender, status, lang });
  }

  return (
    <form onSubmit={onSubmit} style={{display:"grid", gap:8}}>
      <strong>Profile</strong>
      <input placeholder="Name" value={name} onChange={e=>setName(e.target.value)}/>
      <input placeholder="Age" type="number" value={age} onChange={e=>setAge(e.target.value)}/>
      <select value={gender} onChange={e=>setGender(e.target.value)}>
        <option value="">Gender</option>
        <option>female</option><option>male</option><option>other</option>
      </select>
      <select value={status} onChange={e=>setStatus(e.target.value)}>
        <option value="">Status</option>
        <option>medically fit</option><option>pregnant</option>
      </select>
      <select value={lang} onChange={e=>setLang(e.target.value)}>
        <option value="auto">auto</option>
        <option value="en">English</option>
        <option value="hi">Hindi</option>
        <option value="or">Odia</option>
      </select>
      <button>Save</button>
    </form>
  )
}
