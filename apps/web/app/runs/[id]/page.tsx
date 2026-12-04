import Demo from "../../demo/page";
export function generateStaticParams() {
  return [{ id: "sample" }];
}
export default function Page() {
  return <Demo />;
}
