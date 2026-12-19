import { deleteTestUsers } from "./support";

/** Test accounts are deleted even when a scenario failed. */
export default async function globalTeardown(): Promise<void> {
  deleteTestUsers();
}
