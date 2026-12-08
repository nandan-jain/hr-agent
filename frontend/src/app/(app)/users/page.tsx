"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { useConfirm } from "@/components/confirm";
import { Badge, Button, ErrorText, Field, inputClass, Modal, Pager } from "@/components/ui";
import { api, formatDate, type Page, type Role, type RoleInfo, type User } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function UsersPage() {
  const { user: me, can } = useAuth();
  const confirm = useConfirm();
  const isAdmin = can("users:manage");
  const router = useRouter();
  const [data, setData] = useState<Page<User> | null>(null);
  const [roles, setRoles] = useState<RoleInfo[]>([]);
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<User | null>(null);

  useEffect(() => {
    if (!isAdmin) router.replace("/documents");
  }, [isAdmin, router]);

  const load = useCallback(() => {
    api.listUsers(q, page).then(setData).catch((e) => setError(e.message));
  }, [q, page]);

  useEffect(() => {
    if (isAdmin) api.listRoles().then(setRoles).catch(() => {});
  }, [isAdmin]);

  useEffect(() => {
    if (!isAdmin) return;
    const t = setTimeout(load, 200);
    return () => clearTimeout(t);
  }, [load, isAdmin]);

  async function remove(u: User) {
    if (!(await confirm({ title: "Delete user?", message: `${u.email} will be deleted. This can't be undone.` })))
      return;
    setError(null);
    try {
      await api.deleteUser(u.id);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Delete failed");
    }
  }

  if (!isAdmin) return null;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-semibold">Users</h1>
        <input
          className={`${inputClass} ml-auto max-w-xs`}
          placeholder="Search…"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setPage(1);
          }}
        />
        <Button onClick={() => setCreating(true)}>Add user</Button>
      </div>

      <ErrorText error={error} />

      <div className="overflow-x-auto rounded-lg border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
        <table className="w-full text-sm">
          <thead className="border-b border-neutral-200 text-left text-neutral-500 dark:border-neutral-800">
            <tr>
              <th className="px-4 py-2.5 font-medium">Name</th>
              <th className="px-4 py-2.5 font-medium">Role</th>
              <th className="px-4 py-2.5 font-medium">Status</th>
              <th className="hidden px-4 py-2.5 font-medium md:table-cell">Created</th>
              <th className="px-4 py-2.5" />
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 dark:divide-neutral-800">
            {data?.items.map((u) => (
              <tr key={u.id}>
                <td className="px-4 py-2.5">
                  <div className="font-medium">{u.full_name}</div>
                  <div className="text-xs text-neutral-500">{u.email}</div>
                </td>
                <td className="px-4 py-2.5">
                  <Badge tone={u.role === "admin" ? "indigo" : "neutral"}>{u.role}</Badge>
                </td>
                <td className="px-4 py-2.5">
                  <Badge tone={u.is_active ? "green" : "red"}>{u.is_active ? "active" : "disabled"}</Badge>
                </td>
                <td className="hidden px-4 py-2.5 whitespace-nowrap md:table-cell">{formatDate(u.created_at)}</td>
                <td className="px-4 py-2.5">
                  <div className="flex justify-end gap-1">
                    <Button variant="ghost" onClick={() => setEditing(u)}>
                      Edit
                    </Button>
                    {u.id !== me?.id && (
                      <Button variant="ghost" className="text-red-600" onClick={() => remove(u)}>
                        Delete
                      </Button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {data && <Pager page={page} size={data.size} total={data.total} onPage={setPage} />}

      <Modal open={creating} title="Add user" onClose={() => setCreating(false)}>
        <UserForm
          roles={roles}
          onDone={() => {
            setCreating(false);
            load();
          }}
        />
      </Modal>
      <Modal open={!!editing} title="Edit user" onClose={() => setEditing(null)}>
        {editing && (
          <UserForm
            user={editing}
            roles={roles}
            isSelf={editing.id === me?.id}
            onDone={() => {
              setEditing(null);
              load();
            }}
          />
        )}
      </Modal>
    </div>
  );
}

function UserForm({
  user,
  roles,
  isSelf,
  onDone,
}: {
  user?: User;
  roles: RoleInfo[];
  isSelf?: boolean;
  onDone: () => void;
}) {
  const [email, setEmail] = useState(user?.email ?? "");
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>(user?.role ?? "viewer");
  const [active, setActive] = useState(user?.is_active ?? true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (user) {
        await api.updateUser(user.id, {
          full_name: fullName,
          role,
          is_active: active,
          ...(password ? { password } : {}),
        });
      } else {
        await api.createUser({ email, full_name: fullName, password, role });
      }
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <ErrorText error={error} />
      <Field label="Email">
        <input
          className={inputClass}
          type="email"
          required
          disabled={!!user}
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      </Field>
      <Field label="Full name">
        <input className={inputClass} required value={fullName} onChange={(e) => setFullName(e.target.value)} />
      </Field>
      <Field label={user ? "New password (leave blank to keep)" : "Password"}>
        <input
          className={inputClass}
          type="password"
          autoComplete="new-password"
          minLength={8}
          required={!user}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
      </Field>
      <Field label="Role">
        <select
          className={inputClass}
          value={role}
          disabled={isSelf}
          onChange={(e) => setRole(e.target.value as Role)}
        >
          {roles.map((r) => (
            <option key={r.id} value={r.name}>
              {r.name}
              {r.description ? ` — ${r.description}` : ""}
            </option>
          ))}
        </select>
      </Field>
      {user && !isSelf && (
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} />
          Active
        </label>
      )}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={(e) => e.currentTarget.closest("dialog")?.close()}>
          Cancel
        </Button>
        <Button type="submit" disabled={busy}>
          {busy ? "Saving…" : user ? "Save" : "Create"}
        </Button>
      </div>
    </form>
  );
}
