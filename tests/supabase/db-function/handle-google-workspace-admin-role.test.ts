import { randomUUID } from "node:crypto";
import { afterEach, describe, expect, it } from "vitest";
import { adminClient, cleanupTestUser } from "../utils";

describe("北九州市版の管理者権限付与", () => {
  const createdUserIds: string[] = [];

  afterEach(async () => {
    for (const id of createdUserIds) {
      await cleanupTestUser(id);
    }
    createdUserIds.length = 0;
  });

  const cases = [
    ["team-mir.ai", "google"],
    ["example.com", "google"],
    ["team-mir.ai", "email"],
  ];

  for (const [domain, provider] of cases) {
    it(`${domain} / ${provider} にadminを自動付与しない`, async () => {
      const { data, error } =
        await adminClient.auth.admin.createUser({
          email: `test-${randomUUID()}@${domain}`,
          email_confirm: true,
          app_metadata: {
            provider,
            providers: [provider],
          },
        });

      if (error) throw error;

      createdUserIds.push(data.user.id);

      const result = await adminClient.auth.admin.getUserById(
        data.user.id
      );

      if (result.error) throw result.error;

      const roles = result.data.user.app_metadata?.roles;

      expect(
        Array.isArray(roles) && roles.includes("admin")
      ).toBe(false);
    });
  }
});
