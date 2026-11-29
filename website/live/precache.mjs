import { createKernel, nodeFs } from "unkernel/node";

const [distro, output] = process.argv.slice(2);
const vm = await createKernel({ distro, memoryMiB: 256, mounts: { "/mnt/cache": nodeFs(output) } });
const timeout = setTimeout(() => vm.stop(), 120_000);
try {
  const result = await vm.exec("sh", ["-ec", `
    ldconfig
    cp /etc/ld.so.cache /mnt/cache/ld.so.cache
    pixbuf=/usr/lib/aarch64-linux-gnu/gdk-pixbuf-2.0
    "$pixbuf/gdk-pixbuf-query-loaders" "$pixbuf/2.10.0/loaders/"*.so > /mnt/cache/loaders.cache
    grep -q 'libpixbufloader_svg.so' /mnt/cache/loaders.cache
  `], { user: "root" });
  if (result.exitCode !== 0) throw new Error(result.stderr || "Could not generate the guest caches.");
} finally {
  clearTimeout(timeout);
  vm.stop();
}
