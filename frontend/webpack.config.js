const path = require("path");
const HtmlWebpackPlugin = require("html-webpack-plugin");
const MiniCssExtractPlugin = require("mini-css-extract-plugin");

module.exports = (_, argv) => {
  const isProduction = argv.mode === "production";

  return {
    entry: {
      app: "./src/index.js",
      admin: "./src/admin.js",
    },
    output: {
      path: path.resolve(__dirname, "dist"),
      filename: "assets/[name].[contenthash:8].js",
      assetModuleFilename: "assets/[name].[contenthash:8][ext]",
      publicPath: "/",
      clean: true,
    },
    devtool: isProduction ? false : "eval-source-map",
    module: {
      rules: [
        {
          test: /\.css$/i,
          use: [MiniCssExtractPlugin.loader, "css-loader"],
        },
      ],
    },
    plugins: [
      new MiniCssExtractPlugin({
        filename: "assets/[name].[contenthash:8].css",
      }),
      new HtmlWebpackPlugin({
        template: "./src/index.html",
        filename: "index.html",
        chunks: ["app"],
        inject: "body",
      }),
      new HtmlWebpackPlugin({
        template: "./src/admin.html",
        filename: "admin.html",
        chunks: ["admin"],
        inject: "body",
      }),
    ],
    devServer: {
      port: 3000,
      hot: true,
      open: false,
      historyApiFallback: {
        rewrites: [{ from: /^\/admin\/?$/, to: "/admin.html" }],
      },
      client: {
        overlay: true,
      },
      proxy: [
        {
          context: ["/api"],
          target: "http://localhost:8000",
          changeOrigin: true,
          pathRewrite: { "^/api": "" },
        },
      ],
    },
  };
};
