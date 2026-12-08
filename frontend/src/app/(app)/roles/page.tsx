"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { useConfirm } from "@/components/confirm";
import { Badge, Button, ErrorText, Field, inputClass, Modal } from "@/components/ui";
import { api, type Permission, type RoleInfo } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function RolesPage() {
  const { can } = useAuth();
  const confirm = useConfirm();
  const allowed = can("roles:manage");
  const router = useRouter();
  const [roles, setRoles] = useState<RoleInfo[] | null>(null);
  const [permissions, setPermissions] = useState<Permission[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<RoleInfo | null>(null);

  useEffect(() => {
    if (!allowed) router.replace("/documents");
  }, [allowed, router]);

  const load = useCallback(() => {
    api.listRoles().then(setRoles).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!allowed) return;
    load();
    api.listPermissions().then(setPermissions).catch((e) => setError(e.message));
  }, [allowed, load]);

  async function remove(r: RoleInfo) {
    if (!(await confirm({ title: "Delete role?", message: `The "${r.name}" role will be deleted. This can't be undone.` })))
      return;
    setError(null);
    try {
      await api.deleteRole(r.id);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Delete failed");
    }
  }

  if (!allowed) return null;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <div>
          <h1 className="text-xl font-semibold">Roles</h1>
          <p className="text-sm text-neutral-500">Each user has one role. A role grants a set of permissions.</p>
        </div>
        <Button className="ml-auto" onClick={() => setCreating(true)}>
          Add role
        </Button>
      </div>

      <ErrorText error={error} />

      <div className="grid gap-3 sm:grid-cols-2">
        {roles?.map((r) => (
          <div
            key={r.id}
            className="flex flex-col gap-3 rounded-lg border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900"
          >
            <div className="flex items-start gap-2">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="font-semibold">{r.name}</span>
                  {r.is_system && <Badge>built-in</Badge>}
                </div>
                <p className="text-sm text-neutral-500">{r.description || "No description"}</p>
              </div>
              <span className="text-xs whitespace-nowrap text-neutral-500">
                {r.user_count} {r.user_count === 1 ? "user" : "users"}
              </span>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {r.permissions.length ? (
                r.permissions.map((p) => (
                  <Badge key={p} tone="indigo">
                    {p}
                  </Badge>
                ))
              ) : (
                <span className="text-xs text-neutral-500">No permissions</span>
              )}
            </div>
            <div className="mt-auto flex justify-end gap-1">
              <Button variant="ghost" onClick={() => setEditing(r)}>
                Edit
              </Button>
              {!r.is_system && (
                <Button variant="ghost" className="text-red-600" onClick={() => remove(r)}>
                  Delete
                </Button>
              )}
            </div>
          </div>
        ))}
      </div>

      <Modal open={creating} title="Add role" onClose={() => setCreating(false)}>
        <RoleForm
          permissions={permissions}
          onDone={() => {
            setCreating(false);
            load();
          }}
        />
      </Modal>
      <Modal open={!!editing} title="Edit role" onClose={() => setEditing(null)}>
        {editing && (
          <RoleForm
            role={editing}
            permissions={permissions}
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

function RoleForm({
  role,
  permissions,
  onDone,
}: {
  role?: RoleInfo;
  permissions: Permission[];
  onDone: () => void;
}) {
  const [name, setName] = useState(role?.name ?? "");
  const [description, setDescription] = useState(role?.description ?? "");
  const [selected, setSelected] = useState<Set<string>>(new Set(role?.permissions ?? []));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const lockedPerms = role?.name === "admin";

  function toggle(code: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(code)) next.delete(code);
      else next.add(code);
      return next;
    });
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body = {
        description,
        ...(role?.is_system ? {} : { name }),
        ...(lockedPerms ? {} : { permissions: [...selected] }),
      };
      if (role) await api.updateRole(role.id, body);
      else await api.createRole({ name, description, permissions: [...selected] });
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
      <Field label="Name">
        <input
          className={inputClass}
          required
          pattern="[a-z0-9_-]+"
          title="Lowercase letters, numbers, - and _"
          disabled={role?.is_system}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </Field>
      <Field label="Description">
        <input className={inputClass} value={description} onChange={(e) => setDescription(e.target.value)} />
      </Field>
      <fieldset className="space-y-2">
        <legend className="mb-1 text-sm font-medium text-neutral-700 dark:text-neutral-300">Permissions</legend>
        {lockedPerms && <p className="text-xs text-neutral-500">The admin role always has every permission.</p>}
        {permissions.map((p) => (
          <label key={p.code} className="flex items-start gap-2 text-sm">
            <input
              type="checkbox"
              className="mt-0.5"
              disabled={lockedPerms}
              checked={selected.has(p.code)}
              onChange={() => toggle(p.code)}
            />
            <span>
              <span className="font-mono text-xs">{p.code}</span>
              {p.description && <span className="block text-neutral-500">{p.description}</span>}
            </span>
          </label>
        ))}
      </fieldset>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={(e) => e.currentTarget.closest("dialog")?.close()}>
          Cancel
        </Button>
        <Button type="submit" disabled={busy}>
          {busy ? "Saving…" : role ? "Save" : "Create"}
        </Button>
      </div>
    </form>
  );
}
