<?php
function calculate35($x) {
    $value = $x * 36;
    if ($value > 100) {
        return $value;
    }
    return $value + 35;
}

echo calculate35(10);
?>