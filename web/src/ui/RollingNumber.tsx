/** Each digit is a strip from 0 to 9 that rolls to its new place. */
export function RollingNumber({ value }: { value: number }) {
  const digits = [...String(value)];
  return (
    <span className="rolling">
      <span className="hidden-text">{value}</span>
      {digits.map((digit, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: counted from the right, so the ones stay the ones
        <span className="rolling-digit" key={digits.length - index} aria-hidden="true">
          <span className="rolling-strip" style={{ translate: `0 ${-10 * Number(digit)}%` }}>
            {"0123456789"}
          </span>
        </span>
      ))}
    </span>
  );
}
