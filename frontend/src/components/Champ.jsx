export default function Champ({ label, ...props }) {
  return (
    <label className="champ">
      {label}
      <input required {...props} />
    </label>
  );
}
