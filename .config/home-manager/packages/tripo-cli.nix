{ pkgs }:
pkgs.buildNpmPackage (finalAttrs: {
  pname = "tripo-cli";
  version = "0.11.5";

  src = pkgs.fetchurl {
    url = "https://registry.npmjs.org/tripo-cli/-/tripo-cli-${finalAttrs.version}.tgz";
    hash = "sha512-bBz94ilYy8hvkjzafS9jve/qS3Lrt5m4V4ormXxdFeLjQ5GdzdeOPjJgQbAB+76IHGhiyVWjH9nOK0ONTWnDzg==";
  };

  nodejs = pkgs.nodejs_24;
  npmDepsHash = "sha256-vISglw1+PMjuQzSdl5UMBP3eBmz3RRgoyLiAcsCKPuI=";

  # npm配布物はビルド済みのため、実行時依存だけを固定してインストールする。
  postPatch = ''
    ${pkgs.jq}/bin/jq 'del(.devDependencies)' package.json > package.json.tmp
    mv package.json.tmp package.json
    cp ${./tripo-cli-package-lock.json} package-lock.json
  '';
  dontNpmBuild = true;

  meta = {
    description = "Tripo 3D generation CLI";
    homepage = "https://github.com/vast-enterprise/Tripo-API-CLI";
    license = pkgs.lib.licenses.mit;
    mainProgram = "tripo";
  };
})
