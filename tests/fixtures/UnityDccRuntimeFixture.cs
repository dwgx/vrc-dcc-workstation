// Synthetic source-only regression fixture. No vendor meshes or avatar publishing.
// Copy into Assets/Editor of an explicitly designated disposable batch project.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;
using UnityEngine.SceneManagement;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;
using VrcDcc.Tools.Editor;
using nadena.dev.modular_avatar.core;
using nadena.dev.ndmf;
using Object = UnityEngine.Object;

public static class UnityDccRuntimeFixture
{
    static string project, phase, folder, policy;
    static readonly List<object> cases = new List<object>();
    static int failures;
    static GameObject root;
    static VRCAvatarDescriptor desc;
    static Scene scene;
    static void Need(bool ok, string message)
    {
        if (!ok) throw new InvalidOperationException(message);
    }

    static void Check(string name, Action action)
    {
        try { action(); cases.Add(new { name, pass = true }); }
        catch (Exception ex)
        {
            failures++;
            cases.Add(new { name, pass = false, error = ex.ToString() });
        }
    }

    static JObject Args(string name) => new JObject { ["avatar"] = name };
    static JObject Response(object obj) => JObject.FromObject(obj);
    static void Success(object obj)
    {
        var json = Response(obj);
        Need(json.Value<bool>("success"), json.ToString(Formatting.None));
    }
    static void Error(object obj, string code)
    {
        var json = Response(obj);
        Need(!json.Value<bool>("success") && json.Value<string>("code") == code,
            "Expected " + code + ", got " + json.ToString(Formatting.None));
    }

    static void Policy(string name, string token = "fixture", float? hips = null)
    {
        File.WriteAllText(policy, JsonConvert.SerializeObject(new
        {
            schema = 1, avatar = "fixture", unity_root_name = name, body_token = token,
            require_prefab_path = true, expected_hips_y = hips
        }));
    }

    static GameObject Child(GameObject parent, string name, bool active = true)
    {
        var obj = new GameObject(name);
        obj.transform.SetParent(parent.transform, false);
        obj.SetActive(active);
        return obj;
    }

    static GameObject Avatar(string name)
    {
        var obj = new GameObject(name);
        obj.AddComponent<Animator>();
        obj.AddComponent<VRCAvatarDescriptor>();
        return obj;
    }

    static void SetFx(VRCAvatarDescriptor d, AnimatorController controller)
    {
        d.customizeAnimationLayers = true;
        d.baseAnimationLayers = new[] {
            new VRCAvatarDescriptor.CustomAnimLayer { type = VRCAvatarDescriptor.AnimLayerType.Base, isDefault = true },
            new VRCAvatarDescriptor.CustomAnimLayer { type = VRCAvatarDescriptor.AnimLayerType.Additive, isDefault = true },
            new VRCAvatarDescriptor.CustomAnimLayer { type = VRCAvatarDescriptor.AnimLayerType.Gesture, isDefault = true },
            new VRCAvatarDescriptor.CustomAnimLayer { type = VRCAvatarDescriptor.AnimLayerType.Action, isDefault = true },
            new VRCAvatarDescriptor.CustomAnimLayer { type = VRCAvatarDescriptor.AnimLayerType.FX, isDefault = false, animatorController = controller }
        };
        d.specialAnimationLayers = new[] {
            new VRCAvatarDescriptor.CustomAnimLayer { type = VRCAvatarDescriptor.AnimLayerType.Sitting, isDefault = true },
            new VRCAvatarDescriptor.CustomAnimLayer { type = VRCAvatarDescriptor.AnimLayerType.TPose, isDefault = true },
            new VRCAvatarDescriptor.CustomAnimLayer { type = VRCAvatarDescriptor.AnimLayerType.IKPose, isDefault = true }
        };
    }

    static void IdentityCases()
    {
        Policy("FixtureAvatar");
        Check("unique descriptor", () => Success(VrcMaWiringTool.HandleCommand(Args("FixtureAvatar"))));
        Check("same-name non-avatar ignored", () => {
            var decoy = new GameObject("FixtureAvatar");
            try { Success(VrcMaWiringTool.HandleCommand(Args("FixtureAvatar"))); }
            finally { Object.DestroyImmediate(decoy); }
        });
        Check("same-name additive scene ignored", () => {
            var otherScene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            var decoy = Avatar("FixtureAvatar");
            SceneManager.MoveGameObjectToScene(decoy, otherScene);
            SceneManager.SetActiveScene(scene);
            try { Success(VrcMaWiringTool.HandleCommand(Args("FixtureAvatar"))); }
            finally { EditorSceneManager.CloseScene(otherScene, true); }
        });
        Check("duplicate active-scene descriptor refused", () => {
            var decoy = Avatar("FixtureAvatar");
            try { Error(VrcMaWiringTool.HandleCommand(Args("FixtureAvatar")), "AMBIGUOUS_AVATAR"); }
            finally { Object.DestroyImmediate(decoy); }
        });
        Check("foreign root refused even if real descriptor", () => {
            var decoy = Avatar("OtherAvatar");
            try { Error(VrcMaWiringTool.HandleCommand(Args("OtherAvatar")), "AVATAR_POLICY_MISMATCH"); }
            finally { Object.DestroyImmediate(decoy); }
        });
        Check("conflicting aliases refused", () => {
            var args = Args("FixtureAvatar"); args["root"] = "OtherAvatar";
            Error(VrcMaWiringTool.HandleCommand(args), "AVATAR_ARGUMENT_CONFLICT");
        });
        Check("policy reload on same path", () => {
            Policy("OtherAvatar");
            try { Error(VrcMaWiringTool.HandleCommand(Args("FixtureAvatar")), "AVATAR_POLICY_MISMATCH"); }
            finally { Policy("FixtureAvatar"); }
        });
        Check("malformed duplicate policy rejected", () => {
            File.WriteAllText(policy, "{\"schema\":1,\"schema\":1,\"avatar\":\"fixture\",\"unity_root_name\":\"FixtureAvatar\"}");
            try { Error(VrcMaWiringTool.HandleCommand(Args("FixtureAvatar")), "POLICY_INVALID"); }
            finally { Policy("FixtureAvatar"); }
        });
        Check("numeric-string schema rejected", () => {
            File.WriteAllText(policy, "{\"schema\":\"1\",\"avatar\":\"fixture\",\"unity_root_name\":\"FixtureAvatar\"}");
            try { Error(VrcMaWiringTool.HandleCommand(Args("FixtureAvatar")), "POLICY_INVALID"); }
            finally { Policy("FixtureAvatar"); }
        });
        Check("valid policy after malformed policy", () => Success(VrcMaWiringTool.HandleCommand(Args("FixtureAvatar"))));
    }

    static void PrefabCases()
    {
        var source = new GameObject("fixture-prop");
        var prefab = folder + "/fixture-prop.prefab";
        PrefabUtility.SaveAsPrefabAsset(source, prefab);
        Object.DestroyImmediate(source);
        JObject Make(string name)
        {
            var a = Args(name); a["prefabPath"] = prefab; return a;
        }
        Check("prefab positive control", () => Success(VrcPrefabIdentityTool.HandleCommand(Make("FixtureAvatar"))));
        Check("prefab wrong avatar refused", () => {
            Error(VrcPrefabIdentityTool.HandleCommand(Make("WrongAvatar")), "AVATAR_POLICY_MISMATCH");
        });
        Check("prefab token override refused", () => {
            var a = Make("FixtureAvatar"); a["token"] = "prop";
            Error(VrcPrefabIdentityTool.HandleCommand(a), "PREFAB_POLICY_TOKEN_MISMATCH");
        });
        Check("prefab no identity token refused", () => {
            Policy("FixtureAvatar", "");
            try { Error(VrcPrefabIdentityTool.HandleCommand(Make("FixtureAvatar")), "PREFAB_BODY_TOKEN_REQUIRED"); }
            finally { Policy("FixtureAvatar"); }
        });
        Check("non-numeric request hips rejected", () => {
            var a = Make("FixtureAvatar"); a["expectedHipsY"] = "NaN";
            Error(VrcPrefabIdentityTool.HandleCommand(a), "HIPS_POLICY_INVALID");
        });
        Check("invalid slack rejected even without expected hips", () => {
            var a = Make("FixtureAvatar"); a["hipsSlack"] = -1;
            Error(VrcPrefabIdentityTool.HandleCommand(a), "HIPS_POLICY_INVALID");
        });
        Check("configured hips cannot be overridden", () => {
            Policy("FixtureAvatar", "fixture", 0.8f);
            var a = Make("FixtureAvatar"); a["expectedHipsY"] = 1.5f;
            try { Error(VrcPrefabIdentityTool.HandleCommand(a), "HIPS_POLICY_OVERRIDE"); }
            finally { Policy("FixtureAvatar"); }
        });
        Check("invalid policy numeric type rejected", () => {
            var o = JObject.Parse(File.ReadAllText(policy)); o["hips_slack"] = "1000";
            File.WriteAllText(policy, o.ToString());
            try { Error(VrcMaWiringTool.HandleCommand(Args("FixtureAvatar")), "POLICY_INVALID"); }
            finally { Policy("FixtureAvatar"); }
        });
        Check("unmeasured required hips refused", () => {
            Policy("FixtureAvatar", "fixture", 0.8f);
            try { Error(VrcPrefabIdentityTool.HandleCommand(Make("FixtureAvatar")), "HIPS_UNMEASURED"); }
            finally { Policy("FixtureAvatar"); }
        });
    }

    static void ClipCases()
    {
        var a = Child(root, "Duplicate");
        var b = Child(root, "Duplicate");
        try
        {
            var clip = new AnimationClip { name = "InvalidBinding" };
            clip.SetCurve("Duplicate", typeof(GameObject), "m_IsActive", AnimationCurve.Constant(0, 1, 1));
            clip.SetCurve("", typeof(SkinnedMeshRenderer), "blendShape.Absent", AnimationCurve.Constant(0, 1, 100));
            AssetDatabase.CreateAsset(clip, folder + "/BadClip.anim");
            var ctrl = AnimatorController.CreateAnimatorControllerAtPathWithClip(folder + "/Bad.controller", clip);
            SetFx(desc, ctrl);
            var data = Response(VrcClipMissingPathsTool.HandleCommand(Args("FixtureAvatar")));
            Need(data.Value<bool>("success"), data.ToString());
            Check("duplicate animation path is ambiguous", () =>
                Need(data["data"]["miss"].Any(x => x.ToString().Contains("[ambiguous]")), data.ToString()));
            Check("root blendshape binding is checked", () =>
                Need(data["data"]["missShape"].Any(x => x.ToString().Contains("Absent")), data.ToString()));
        }
        finally { Object.DestroyImmediate(a); Object.DestroyImmediate(b); }
    }

    static VRCExpressionsMenu.Control Toggle(string name, string parameter, float value) =>
        new VRCExpressionsMenu.Control { name = name, type = VRCExpressionsMenu.Control.ControlType.Toggle,
            parameter = new VRCExpressionsMenu.Control.Parameter { name = parameter }, value = value };
    static VRCExpressionsMenu NewMenu(string filename, params VRCExpressionsMenu.Control[] controls)
    {
        var m = ScriptableObject.CreateInstance<VRCExpressionsMenu>();
        m.controls = controls.ToList();
        AssetDatabase.CreateAsset(m, folder + "/" + filename + ".asset");
        return m;
    }
    static AnimatorController WardrobeController()
    {
        var ctrl = AnimatorController.CreateAnimatorControllerAtPath(folder + "/Wardrobe.controller");
        ctrl.AddParameter("FixtureOutfit", AnimatorControllerParameterType.Int);
        ctrl.AddParameter("FixtureKeep", AnimatorControllerParameterType.Bool);
        var sm = ctrl.layers[0].stateMachine;
        AnimatorState[] states = new AnimatorState[3];
        for (int i = 0; i < states.Length; i++)
        {
            var clip = new AnimationClip { name = "Outfit" + i };
            clip.SetCurve("OutfitA", typeof(GameObject), "m_IsActive", AnimationCurve.Constant(0,1,i == 1 ? 1 : 0));
            clip.SetCurve("OutfitB", typeof(GameObject), "m_IsActive", AnimationCurve.Constant(0,1,i == 2 ? 1 : 0));
            AssetDatabase.CreateAsset(clip, folder + "/Outfit" + i + ".anim");
            var st = sm.AddState("Outfit" + i);
            st.motion = clip; st.writeDefaultValues = false; states[i] = st;
            var tr = sm.AddAnyStateTransition(st);
            tr.duration = 0; tr.hasExitTime = false; tr.canTransitionToSelf = false;
            tr.AddCondition(AnimatorConditionMode.Equals, i, "FixtureOutfit");
        }
        sm.defaultState = states[0];
        foreach (var mode in new[]{AnimatorConditionMode.Less,AnimatorConditionMode.Greater})
        {
            var tr = sm.AddAnyStateTransition(states[0]);
            tr.duration = 0; tr.hasExitTime = false; tr.canTransitionToSelf = false;
            tr.AddCondition(mode, mode == AnimatorConditionMode.Less ? 0 : 2, "FixtureOutfit");
        }
        ctrl.AddLayer("Keep Feature");
        var layers = ctrl.layers; layers[1].defaultWeight = 1; ctrl.layers = layers;
        var keepSm = ctrl.layers[1].stateMachine;
        for (int i = 0; i < 2; i++)
        {
            var clip = new AnimationClip { name = "Keep" + i };
            clip.SetCurve("KeepAccessory", typeof(GameObject), "m_IsActive", AnimationCurve.Constant(0,1,i));
            AssetDatabase.CreateAsset(clip, folder + "/Keep" + i + ".anim");
            var state = keepSm.AddState("Keep" + i); state.motion = clip; state.writeDefaultValues = false;
            var tr = keepSm.AddAnyStateTransition(state); tr.hasExitTime = false; tr.duration = 0; tr.canTransitionToSelf = false;
            tr.AddCondition(i == 1 ? AnimatorConditionMode.If : AnimatorConditionMode.IfNot, 0, "FixtureKeep");
            if(i == 1) keepSm.defaultState = state;
        }
        return ctrl;
    }
    static Dictionary<string,string> Hashes()
    {
        using (var sha = SHA256.Create())
            return Directory.GetFiles(folder, "*", SearchOption.AllDirectories)
                .ToDictionary(x => x, x => Convert.ToBase64String(sha.ComputeHash(File.ReadAllBytes(x))));
    }

    static void WardrobeCase()
    {
        var a = Child(root, "OutfitA", false);
        var b = Child(root, "OutfitB", false);
        var keep = GameObject.CreatePrimitive(PrimitiveType.Cube);
        keep.name = "KeepAccessory";
        keep.transform.SetParent(root.transform, false);
        Object.DestroyImmediate(keep.GetComponent<Collider>());
        // Real SDK menu + parameters; MA adds an independently authored wardrobe.
        var original = NewMenu("OriginalMenu", Toggle("Keep feature", "FixtureKeep", 1));
        var clothes = NewMenu("WardrobeSubmenu", Toggle("Outfit A", "FixtureOutfit", 1), Toggle("Outfit B", "FixtureOutfit", 2));
        var addition = NewMenu("WardrobeInstall", new VRCExpressionsMenu.Control {
            name = "Wardrobe", type = VRCExpressionsMenu.Control.ControlType.SubMenu, subMenu = clothes
        });
        var parameters = ScriptableObject.CreateInstance<VRCExpressionParameters>();
        parameters.parameters = new [] {
            new VRCExpressionParameters.Parameter { name = "FixtureOutfit", valueType = VRCExpressionParameters.ValueType.Int, defaultValue = 0, saved = true },
            new VRCExpressionParameters.Parameter { name = "FixtureKeep", valueType = VRCExpressionParameters.ValueType.Bool, defaultValue = 1, saved = true }
        };
        AssetDatabase.CreateAsset(parameters, folder + "/Params.asset");
        desc.customExpressions = true; desc.expressionsMenu = original; desc.expressionParameters = parameters;
        var host = Child(root, "WardrobeInstaller");
        var installer = host.AddComponent<ModularAvatarMenuInstaller>();
        installer.menuToAppend = addition;
        installer.installTargetMenu = null; // install at root, not the source menu asset
        SetFx(desc, WardrobeController());
        AssetDatabase.SaveAssets();
        var path = folder + "/Fixture.unity";
        Need(EditorSceneManager.SaveScene(scene, path), "Could not save synthetic source scene");
        var before = Hashes();
        var generated = AvatarProcessor.ManualProcessAvatar(root);
        Need(generated != null && generated != root, "Expected disposable generated clone");
        try
        {
            var gd = generated.GetComponent<VRCAvatarDescriptor>();
            Need(gd != null && gd.expressionsMenu != null, "Generated descriptor/menu missing");
            var menu = gd.expressionsMenu.controls;
            Need(menu.Any(c => c.name == "Keep feature"), "Original menu entry lost");
            var wardrobe = menu.Single(c => c.name == "Wardrobe");
            Need(wardrobe.subMenu != null, "Generated wardrobe submenu missing");
            Need(wardrobe.subMenu.controls.Count == 2, "Expected two generated outfit controls");
            Need(wardrobe.subMenu.controls.Any(c => c.parameter.name == "FixtureOutfit" && c.value == 1), "A control wrong");
            Need(wardrobe.subMenu.controls.Any(c => c.parameter.name == "FixtureOutfit" && c.value == 2), "B control wrong");
            Need(gd.expressionParameters.parameters.Any(x => x.name == "FixtureKeep" && x.defaultValue == 1), "Original parameter lost");
            Need(gd.expressionParameters.parameters.Any(x => x.name == "FixtureOutfit" && x.valueType == VRCExpressionParameters.ValueType.Int && x.defaultValue == 0), "Outfit parameter wrong");
            Need(original.controls.Count == 1, "Source menu mutated");
            var fx = gd.baseAnimationLayers.Single(l => l.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController;
            Need(fx != null, "Generated FX missing");
            var graph = PlayableGraph.Create("FixtureOutfitEvaluation");
            try
            {
                var anim = generated.GetComponent<Animator>();
                anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                var playable = AnimatorControllerPlayable.Create(graph, fx);
                var output = AnimationPlayableOutput.Create(graph, "FixtureFX", anim);
                output.SetSourcePlayable(playable);
                graph.SetTimeUpdateMode(DirectorUpdateMode.Manual);
                graph.Play();
                playable.SetBool("FixtureKeep", true);
                foreach (int value in new[]{0, 1, 2, 1, 0, 3, -1, 2, 0})
                {
                    playable.SetInteger("FixtureOutfit", value);
                    for (int tick = 0; tick < 8; tick++) graph.Evaluate(0.05f);
                    Need(generated.transform.Find("OutfitA").gameObject.activeSelf == (value == 1), "A at " + value);
                    Need(generated.transform.Find("OutfitB").gameObject.activeSelf == (value == 2), "B at " + value);
                    Need(generated.transform.Find("KeepAccessory") != null && generated.transform.Find("KeepAccessory").gameObject.activeSelf, "Keep at " + value);
                }
                playable.SetInteger("FixtureOutfit", 2); playable.SetBool("FixtureKeep", false);
                for(int tick=0;tick<8;tick++) graph.Evaluate(0.05f);
                Need(!generated.transform.Find("KeepAccessory").gameObject.activeSelf && generated.transform.Find("OutfitB").gameObject.activeSelf, "Independent feature off");
                playable.SetBool("FixtureKeep", true);
                for(int tick=0;tick<8;tick++) graph.Evaluate(0.05f);
                Need(generated.transform.Find("KeepAccessory").gameObject.activeSelf && generated.transform.Find("OutfitB").gameObject.activeSelf, "Independent feature restored");
            }
            finally { if (graph.IsValid()) graph.Destroy(); }
            Need(!a.activeSelf && !b.activeSelf && keep.activeSelf, "Source object states mutated");
        }
        finally { Object.DestroyImmediate(generated); }
        AssetDatabase.SaveAssets();
        var after = Hashes();
        Need(before.Count == after.Count && before.All(x => after.TryGetValue(x.Key, out var hash) && hash == x.Value),
            "Source fixture asset bytes drifted");
    }

    public static void Run()
    {
        project = Path.GetFullPath(Path.Combine(Application.dataPath, ".."));
        var expected = Environment.GetEnvironmentVariable("VRC_DCC_FIXTURE_PROJECT");
        phase = Environment.GetEnvironmentVariable("VRC_DCC_FIXTURE_PHASE");
        if (!Application.isBatchMode || string.IsNullOrWhiteSpace(expected) ||
            !string.Equals(project, Path.GetFullPath(expected), StringComparison.OrdinalIgnoreCase) ||
            !File.Exists(Path.Combine(project,"FixtureOnly.marker")) ||
            File.ReadAllText(Path.Combine(project,"FixtureOnly.marker")).Trim() != "synthetic fixture; no production assets" ||
            string.IsNullOrEmpty(phase) || !System.Text.RegularExpressions.Regex.IsMatch(phase, @"\A[a-z][a-z0-9-]{0,39}\z"))
            throw new InvalidOperationException("Explicit disposable fixture batch project required");
        folder = "Assets/FixtureAssets_" + phase;
        policy = Path.Combine(Application.dataPath, "VrcDcc", "POLICY.json");
        string receipt = Path.Combine(project, "fixture-" + phase + ".json");
        if (Directory.Exists(folder) || File.Exists(receipt)) throw new InvalidOperationException("Use a new fixture phase");
        try
        {
            AssetDatabase.CreateFolder("Assets", "FixtureAssets_" + phase);
            scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            root = Avatar("FixtureAvatar");
            desc = root.GetComponent<VRCAvatarDescriptor>();
            Need(EditorSceneManager.SaveScene(scene, folder + "/Identity.unity"), "Save initial synthetic scene before additive test");
            IdentityCases();
            PrefabCases();
            ClipCases();
            Check("MA generated wardrobe, selector and preserved feature", WardrobeCase);
        }
        catch (Exception ex)
        {
            failures++; cases.Add(new { name = "fixture setup", pass = false, error = ex.ToString() });
        }
        File.WriteAllText(receipt, JsonConvert.SerializeObject(new {
            phase, scope = "real_editor_named_handlers_and_generated_synthetic_wardrobe_not_mcp_transport_or_client",
            unity = Application.unityVersion, cases, failures, ok = failures == 0
        }, Formatting.Indented));
        Debug.Log("VRC_DCC_FIXTURE_RESULT " + receipt + " failures=" + failures);
        EditorApplication.Exit(failures == 0 ? 0 : 2);
    }
}
