/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'export',
  distDir: 'out',
  images: {
    unoptimized: true,
  },
  // Ensure trailing slashes are added for offline file loading compatibility
  trailingSlash: true,
};

module.exports = nextConfig;
