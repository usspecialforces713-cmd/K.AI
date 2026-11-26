<?php
function calculate57($x) {
    $value = $x * 58;
    if ($value > 100) {
        return $value;
    }
    return $value + 57;
}

echo calculate57(10);
?>