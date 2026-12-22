import { useEffect, useState } from "react";
import { cloud } from "./cloud";
import { Card, Form, money, pct } from "./ui";

export function PrivateFiles({ avatar = false }) {
  const [folder, setFolder] = useState("");
  const [files, list] = useState([]);
  const [error, fail] = useState("");
  const [revision, reload] = useState(0);
  const [preview, image] = useState("");
  const bucket = cloud.storage.from(
    avatar ? "investor-avatars" : "portfolio-documents",
  );
  const types = avatar
    ? ["image/png", "image/jpeg"]
    : ["application/pdf", "text/csv"];
  const limit = avatar ? 2 : 5;
  useEffect(() => {
    let active = true,
      url;
    async function load() {
      const {
        data: { session },
      } = await cloud.auth.getSession();
      if (!session || !active) return;
      const path = session.user.id;
      setFolder(path);
      const { data, error } = await bucket.list(path, {
        sortBy: { column: "created_at", order: "desc" },
      });
      if (error) throw error;
      if (!active) return;
      list(data);
      image("");
      if (avatar && data.length) {
        const result = await bucket.download(path + "/" + data[0].name);
        if (result.error) throw result.error;
        if (active) {
          url = URL.createObjectURL(result.data);
          image(url);
        }
      }
    }
    load().catch((e) => {
      if (active) fail(e.message);
    });
    return () => {
      active = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [avatar, revision]);
  return (
    <Card title={avatar ? "Profile image" : "Private portfolio files"}>
      {preview && (
        <img width="96" height="96" src={preview} alt="Your profile" />
      )}
      <p>
        {avatar
          ? "JPG or PNG. The latest upload appears here."
          : "PDF or CSV. Stored privately for this account."}{" "}
        Up to {limit} MB.
      </p>
      {error && <p role="alert">{error}</p>}
      {folder && (
        <Form
          label="Upload"
          submit={async ({ file }, form) => {
            if (
              !file.size ||
              file.size > limit * 1024 * 1024 ||
              !types.includes(file.type)
            )
              throw new Error("Check the file size and format.");
            const name =
              crypto.randomUUID() +
              "-" +
              file.name.replace(/[^a-zA-Z0-9_.-]/g, "_");
            const { error } = await bucket.upload(folder + "/" + name, file, {
              upsert: false,
            });
            if (error) throw error;
            form.reset();
            fail("");
            reload((n) => n + 1);
          }}
        >
          <label>
            {avatar ? "Profile picture" : "Portfolio document"}
            <input name="file" type="file" required accept={types.join(",")} />
          </label>
        </Form>
      )}
      {files.map((file) => (
        <div className="row" key={file.id}>
          <span style={{ overflowWrap: "anywhere" }}>
            {file.name.slice(37) || file.name}
          </span>
          <button
            onClick={async () => {
              const { data, error } = await bucket.download(
                folder + "/" + file.name,
              );
              if (error) return fail(error.message);
              const a = document.createElement("a");
              a.href = URL.createObjectURL(data);
              a.download = file.name.slice(37) || file.name;
              a.click();
              setTimeout(() => URL.revokeObjectURL(a.href), 1000);
            }}
          >
            Download
          </button>
          <button
            onClick={async () => {
              if (!confirm("Delete this private file?")) return;
              const { error } = await bucket.remove([folder + "/" + file.name]);
              if (error) return fail(error.message);
              fail("");
              reload((n) => n + 1);
            }}
          >
            Delete
          </button>
        </div>
      ))}
    </Card>
  );
}

export function CostSummary({ id }) {
  const [summary, show] = useState();
  return (
    <details>
      <summary>Cost concentration</summary>
      <Form
        label="Calculate concentration"
        submit={async () => {
          show(null);
          const { data, error } = await cloud.functions.invoke(
            "portfolio-summary",
            { body: { portfolioId: id } },
          );
          if (error) throw error;
          show(data);
        }}
      />
      {summary && (
        <p>
          {summary.count} holdings · {money(summary.basis)} invested
          {summary.largest &&
            " · " +
              summary.largest +
              " accounts for " +
              pct(summary.shareOfCost) +
              " of cost basis."}
        </p>
      )}
    </details>
  );
}
