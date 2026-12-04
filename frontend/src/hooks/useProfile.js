import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getMissingInfo, getProfile, saveProfile } from "../api/profile.js";

export const useProfile = () => useQuery({ queryKey: ["profile"], queryFn: getProfile });

export const useMissingInfo = () => useQuery({ queryKey: ["missing-info"], queryFn: getMissingInfo });

export const useSaveProfile = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: saveProfile,
    onSuccess: (data) => {
      queryClient.setQueryData(["profile"], data);
      queryClient.invalidateQueries({ queryKey: ["missing-info"] });
    },
  });
};
