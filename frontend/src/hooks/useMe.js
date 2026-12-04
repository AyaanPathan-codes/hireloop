import { useQuery } from "@tanstack/react-query";
import { getMe } from "../api/auth.js";

export const useMe = () => useQuery({ queryKey: ["me"], queryFn: getMe });
