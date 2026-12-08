using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;
using VRC.SDK3.Avatars.Components;

namespace VrcDcc.Tools.Editor
{
    /// <summary>
    /// Fail-closed identity. Zero candidates = not applicable. Two+ = ambiguous.
    /// Never return the first of many.
    /// </summary>
    internal static class VrcDccIdentity
    {
        public const string Ok = "ok";
        public const string NotApplicable = "not_applicable";
        public const string Ambiguous = "ambiguous";
        public const string MissingPath = "missing_policy_path";
        public const string BadPolicy = "bad_policy";

        public struct Pick
        {
            public string status;
            public Transform transform;
            public string path;
            public string[] candidates;
            public string wanted;
        }

        public static List<GameObject> FindExactName(string name)
        {
            var hits = new List<GameObject>();
            if (string.IsNullOrEmpty(name)) return hits;
            var scene = SceneManager.GetActiveScene();
            if (!scene.IsValid() || !scene.isLoaded) return hits;
            foreach (var root in scene.GetRootGameObjects())
                foreach (var desc in root.GetComponentsInChildren<VRCAvatarDescriptor>(true))
                    if (desc != null && desc.gameObject.name == name && !hits.Contains(desc.gameObject))
                        hits.Add(desc.gameObject);
            return hits;
        }

        public static string[] Paths(List<GameObject> gos, int cap)
        {
            var n = gos == null ? 0 : gos.Count;
            if (n > cap) n = cap;
            var rows = new string[n];
            for (var i = 0; i < n; i++)
                rows[i] = VrcDccCommon.PathOf(gos[i] != null ? gos[i].transform : null);
            return rows;
        }

        // Exact Unity animation paths; empty means the root. Never resolve a
        // duplicate sibling by enumeration order.
        public static string ResolveAnimationPath(Transform root, string relative, out Transform found)
        {
            found = null;
            if (root == null || relative == null) return MissingPath;
            if (relative.Length == 0) { found = root; return Ok; }
            var t = root;
            foreach (var part in relative.Split('/'))
            {
                if (part.Length == 0 || part == "." || part == "..") return BadPolicy;
                Transform next = null;
                for (int i=0; i<t.childCount; i++)
                {
                    var c=t.GetChild(i);
                    if (c.name != part) continue;
                    if (next != null) return Ambiguous;
                    next=c;
                }
                if (next == null) return MissingPath;
                t=next;
            }
            found=t;
            return Ok;
        }

        public static Transform FindRelative(Transform root, string relative)
        {
            if (root == null || string.IsNullOrWhiteSpace(relative)) return null;
            var p=relative.Replace('\\','/').Trim().Trim('/');
            if (p == root.name) return root;
            var prefix=root.name+"/";
            if (p.StartsWith(prefix, System.StringComparison.Ordinal)) p=p.Substring(prefix.Length);
            return ResolveAnimationPath(root,p,out var found)==Ok ? found : null;
        }

        public static Pick UniqueTransform(Transform root, string explicitPath, List<Transform> discovered)
        {
            var actual=new List<Transform>();
            if (discovered != null)
                foreach (var t in discovered)
                    if (t != null && root != null && (t == root || t.IsChildOf(root)) && !actual.Contains(t)) actual.Add(t);
            var cand=actual.ConvertAll(VrcDccCommon.PathOf);
            if (!string.IsNullOrEmpty(explicitPath))
            {
                var wanted=explicitPath.Trim();
                if (wanted.Length == 0 || root == null) return Result(BadPolicy,null,cand,explicitPath);
                var p=wanted.Replace('\\','/').Trim('/');
                if (p==root.name) p="";
                else if (p.StartsWith(root.name+"/",System.StringComparison.Ordinal)) p=p.Substring(root.name.Length+1);
                var status=ResolveAnimationPath(root,p,out var t);
                if (status!=Ok) return Result(status,null,cand,wanted);
                if (!actual.Contains(t)) return Result(MissingPath,null,cand,wanted);
                return Result(Ok,t,new List<string>{VrcDccCommon.PathOf(t)},wanted);
            }
            if (actual.Count==0) return Result(NotApplicable,null,cand,null);
            if (actual.Count>1) return Result(Ambiguous,null,cand,null);
            return Result(Ok,actual[0],cand,null);
        }

        static Pick Result(string status, Transform t, List<string> cand, string wanted)
        {
            var cap = cand.Count > 8 ? 8 : cand.Count;
            var rows = new string[cap];
            for (var i = 0; i < cap; i++) rows[i] = cand[i];
            return new Pick
            {
                status = status,
                transform = t,
                path = t != null ? VrcDccCommon.PathOf(t) : "",
                candidates = rows,
                wanted = wanted ?? ""
            };
        }

        public static List<Transform> NippleSmrs(Transform av)
        {
            var hits = new List<Transform>();
            if (av == null) return hits;
            var smrs = av.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            for (var i = 0; i < smrs.Length; i++)
            {
                var smr = smrs[i];
                if (smr == null || smr.sharedMesh == null) continue;
                var mesh = smr.sharedMesh;
                var ok = false;
                for (var si = 0; si < mesh.blendShapeCount; si++)
                {
                    if (mesh.GetBlendShapeName(si).IndexOf("Nipple_") >= 0)
                    {
                        ok = true;
                        break;
                    }
                }
                if (ok) hits.Add(smr.transform);
            }
            return hits;
        }

        public static List<Transform> GogoRoots(Transform av)
        {
            var hits = new List<Transform>();
            if (av == null) return hits;
            var trs = av.GetComponentsInChildren<Transform>(true);
            for (var i = 0; i < trs.Length; i++)
            {
                var tr = trs[i];
                if (tr != null && tr.name.IndexOf("GogoLoco") >= 0)
                    hits.Add(tr);
            }
            return hits;
        }
    }
}
