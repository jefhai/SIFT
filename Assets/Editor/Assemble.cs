using System;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

public static class Assemble
{
    [MenuItem("Sift/Prepare scenes")]
    public static void Prepare(){
        PlayerSettings.companyName="Fieldwork";
        PlayerSettings.productName="Sift";
        PlayerSettings.SplashScreen.show=false;
        PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.StandaloneWindows64,false);
        PlayerSettings.SetGraphicsAPIs(BuildTarget.StandaloneWindows64,new[]{GraphicsDeviceType.Direct3D11});
        PlayerSettings.colorSpace=ColorSpace.Linear;
        PlayerSettings.fullScreenMode=FullScreenMode.Windowed;
        PlayerSettings.defaultScreenWidth=1440;
        PlayerSettings.defaultScreenHeight=900;
        PlayerSettings.resizableWindow=true;
        PlayerSettings.runInBackground=true;
        PlayerSettings.usePlayerLog=true;
        PlayerSettings.SetScriptingBackend(UnityEditor.Build.NamedBuildTarget.Standalone, ScriptingImplementation.Mono2x);
        var mat="Assets/Resources/Resin.mat";
        if(!AssetDatabase.LoadAssetAtPath<Material>(mat)) AssetDatabase.CreateAsset(new Material(Shader.Find("Standard")), mat);
        string[] scenes = {"Lab", "Talus", "Grain", "EXAMM", "EXAMM2", "TRACE", "EXAMM3", "EXAMM4", "EXAMM5", "EXAMM6", "EXAMM7", "EXAMM8", "EXAMM9", "EXAMM10", "EXAMM11", "EXAMM12", "EXAMM13", "EXAMM14", "CatDrop", "Cleanup", "EXAMM16", "Auger"};
        foreach(string name in scenes){
            string path="Assets/Scenes/"+name+".unity";
            var scene=System.IO.File.Exists(path) ? EditorSceneManager.OpenScene(path) : EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            var root=scene.GetRootGameObjects().FirstOrDefault() ?? new GameObject("Sift • "+name);
            if(!root.GetComponent<Studio>()) root.AddComponent<Studio>();
            EditorSceneManager.SaveScene(scene,path);
        }
        EditorBuildSettings.scenes=scenes.Select(n=>new EditorBuildSettingsScene("Assets/Scenes/"+n+".unity",true)).ToArray();
        EditorSceneManager.OpenScene(EditorBuildSettings.scenes[0].path);
        AssetDatabase.SaveAssets();
    }
    [MenuItem("Sift/Build Windows")]
    public static void Build(){
        Prepare();
        var report=BuildPipeline.BuildPlayer(EditorBuildSettings.scenes,"Play/Sift.exe", BuildTarget.StandaloneWindows64, BuildOptions.None);
        if(report.summary.result!=UnityEditor.Build.Reporting.BuildResult.Succeeded) throw new Exception("Player build failed");
    }
}
