{
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/26.05";
    nixpkgs-blender.url =
      "github:NixOS/nixpkgs/d674d9f0c1c4e2325f17eab20a7909d27740e702";
    # unstableから最新のcodex, typst, rust-analyzerを取得
    nixpkgs-unstable.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    # for yazi version 26.1.4
    nixpkgs-yazi.url =
      "github:NixOS/nixpkgs/a56cd57f820aff743ba6aaa7894f88ed77f085a9";
    home-manager = {
      url = "github:nix-community/home-manager/release-26.05";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    nixgl = { url = "github:nix-community/nixGL"; };
    # バージョン指定のnixpkgsをnix-darwinと併用する場合はnixpkgs-xx.xx-darwinブランチが必要
    nixpkgs-darwin.url = "github:NixOS/nixpkgs/nixpkgs-25.11-darwin";
    nix-darwin = {
      url = "github:LnL7/nix-darwin/nix-darwin-25.11";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    llm-agents.url = "github:numtide/llm-agents.nix";
    hunk = {
      url = "github:modem-dev/hunk";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    herdr = {
      url = "github:ogulcancelik/herdr";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    hyprland.url = "github:hyprwm/Hyprland";
    hyprland-plugins = {
      url = "github:hyprwm/hyprland-plugins";
      inputs.hyprland.follows = "hyprland";
    };
    piExtensions = {
      url = "github:ano333333/pi-extensions";
      flake = false;
    };
    piToolsSaira = {
      url = "github:SairaDev02/pi-tools-saira";
      flake = false;
    };
    zeno = {
      url = "github:yuki-yano/zeno.zsh";
      flake = false;
    };
    # Hermes Gateway の設定（.config/home-manager/agent-herness.nix）。commit 済みの内容を読む。
    agent-herness.url = "git+file:///home/ano3/agent-herness-test";
  };

  outputs = { self, nixpkgs, home-manager, nixgl, nixpkgs-darwin, nix-darwin
    , nixpkgs-blender, nixpkgs-unstable, nixpkgs-yazi, llm-agents, hyprland
    , hyprland-plugins, hunk, herdr, piExtensions, piToolsSaira, zeno
    , agent-herness, }@inputs:

    let
      systems = [ "x86_64-linux" "aarch64-darwin" ];
      appsForSystems = nixpkgs.lib.genAttrs systems (system:
        let
          # nix-darwinと併用するか否かでnixpkgsのブランチを分ける
          pkgs = if builtins.match "^.*-darwin" system != null then
            import nixpkgs-darwin { inherit system; }
          else
            import nixpkgs { inherit system; };
          # updateコマンドに指定するために、homeManagerUpdate.shをnixストアにコピー
          homeManagerUpdate = pkgs.writeShellApplication {
            name = "home-manager-update";
            runtimeInputs = [ pkgs.nix ];
            text = pkgs.lib.readFile ./scripts/homeManagerUpdate.sh;
          };
          # updateFlakeコマンドに指定するために、flakeUpdate.shをnixストアにコピー
          flakeUpdate = pkgs.writeShellApplication {
            name = "flake-update";
            runtimeInputs = [ pkgs.nix ];
            text = pkgs.lib.readFile ./scripts/flakeUpdate.sh;
          };
          initDocker = import ./scripts/initDocker.nix { inherit pkgs; };
        in {
          update = {
            type = "app";
            program = "${homeManagerUpdate}/bin/home-manager-update";
          };
          updateFlake = {
            type = "app";
            program = "${flakeUpdate}/bin/flake-update";
          };
          initDocker = {
            type = "app";
            program = "${initDocker}/bin/initDocker";
          };
        } // pkgs.lib.optionalAttrs (system == "x86_64-linux") {
          csp4 = {
            type = "app";
            program = "${import ./scripts/csp4.nix { inherit pkgs; }}/bin/csp4";
          };
        });
      extraSpecialArgs = system: {
        inherit inputs;
        inherit piExtensions;
        inherit piToolsSaira;
        inherit zeno;
        system = system;
        pkgs-unstable =
          let unstablePkgs = import nixpkgs-unstable { system = system; };
          in {
            typst = unstablePkgs.typst;
            rust-analyzer = unstablePkgs.rust-analyzer;
            # codexはnixpkgs 25.11のrustc 1.91では依存のsqlx 0.9が
            # 要求するrustc 1.94を満たせないため、unstableのものを使う
            rustPlatform = unstablePkgs.rustPlatform;
            aws-lc = unstablePkgs.aws-lc;
            # codediff-nvimはnixpkgs 25.11のもの(2.x)が古いためunstableを使用
            codediff-nvim = unstablePkgs.vimPlugins.codediff-nvim;
          };
        pkgs-blender = import nixpkgs-blender {
          system = system;
          config.allowUnfree = true;
        };
        pkgs-yazi = let yaziPkgs = import nixpkgs-yazi { system = system; };
        in {
          yazi = yaziPkgs.yazi;
          yaziPlugins = yaziPkgs.yaziPlugins;
          vimPlugins.yazi-nvim = yaziPkgs.vimPlugins.yazi-nvim;
        };
        llm-agents = llm-agents.packages.${system};
        hyprland = hyprland.packages.${system};
        hyprland-plugins = hyprland-plugins.packages.${system};
      };
      homeConfigurationFor = system:
        home-manager.lib.homeManagerConfiguration {
          pkgs = import nixpkgs { system = system; };
          extraSpecialArgs = extraSpecialArgs system;
          modules = [ ./.config/home-manager/home.nix ];
        };
    in {
      apps = appsForSystems;

      nixosConfigurations.nixos = nixpkgs.lib.nixosSystem {
        system = "x86_64-linux";
        modules = [
          ./configuration.nix
          home-manager.nixosModules.default
          {
            home-manager = {
              useGlobalPkgs = true;
              useUserPackages = true;
              users.ano3 = ./.config/home-manager/home.nix;
              extraSpecialArgs = extraSpecialArgs "x86_64-linux";
            };
          }
        ];
        specialArgs = { inherit inputs; };
      };

      homeConfigurations = {
        linux = homeConfigurationFor "x86_64-linux";
        darwin = homeConfigurationFor "aarch64-darwin";
      };

      darwinConfigurations.darwin = nix-darwin.lib.darwinSystem {
        system = "aarch64-darwin";
        modules = [ ./.config/nix-darwin/default.nix ];
      };
    };
}
