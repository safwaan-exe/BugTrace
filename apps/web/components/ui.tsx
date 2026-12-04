import * as TabsPrimitive from "@radix-ui/react-tabs";
export function Tabs({
  items,
  value,
  onChange,
}: {
  items: string[];
  value: string;
  onChange: (s: string) => void;
}) {
  return (
    <TabsPrimitive.Root value={value} onValueChange={onChange}>
      <TabsPrimitive.List className="tabs" aria-label="Artifact stages">
        {items.map((item) => (
          <TabsPrimitive.Trigger
            key={item}
            value={item}
            onClick={() => onChange(item)}
          >
            {item}
          </TabsPrimitive.Trigger>
        ))}
      </TabsPrimitive.List>
    </TabsPrimitive.Root>
  );
}
export function Code({ text, diff = false }: { text: string; diff?: boolean }) {
  return (
    <pre
      className="code"
      tabIndex={0}
      aria-label={diff ? "Patch diff" : "Source code"}
    >
      {text.split("\n").map((line, i) => (
        <span
          className={
            diff
              ? line.startsWith("+")
                ? "added"
                : line.startsWith("-")
                  ? "removed"
                  : ""
              : ""
          }
          key={i}
        >
          <i aria-hidden="true">{i + 1}</i>
          {line || " "}
          <br />
        </span>
      ))}
    </pre>
  );
}
